import os
import sys
import json
import pandas as pd

# 动态获取项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(project_root)

from src.utils.db_connector import DatabaseConnector
from src.utils.llm_api import LLMService
from src.task2_assistant.visualizer import FinancialVisualizer
from src.task2_assistant.text_to_sql import DB_SCHEMA


class OfficialTask2Runner:
    def __init__(self, api_key, db_password):
        self.llm = LLMService(api_key=api_key)
        self.db = DatabaseConnector(password=db_password)
        self.visualizer = FinancialVisualizer()
        print("✅ 任务二 智能问数与制图引擎启动完毕！\n")

    def run_pipeline(self, q_id, question_json_str):
        print(f"=======================================================")
        print(f"🎯 正在处理任务二题目 [{q_id}]")

        # 1. 解析官方的 [{"Q": "..."}] 输入
        try:
            q_list = json.loads(question_json_str)
        except Exception:
            q_list = [{"Q": question_json_str}]

        dialogue_history = []
        answer_block = []
        final_sql = "无"
        final_chart_format = "无"

        # 遍历每一轮对话
        for turn_idx, q_item in enumerate(q_list):
            current_q = q_item["Q"]
            print(f"\n👤 [用户]: {current_q}")

            # ---------------------------------------------------------
            # 步骤 1：LLM 多轮意图分析与路由
            # ---------------------------------------------------------
            planning_prompt = f"""
            你是一个财报智能问数助手。
            历史对话上下文：{dialogue_history}
            当前用户提问：{current_q}

            请判断，结合历史对话，当前用户的意图是否至少包含目标（如公司、指标等）且能够生成合理的SQL查询。
            【核心规则】：
            1. 若用户提到“所有”、“全部”、“历年”等词（例如“所有的利润数据”、“金花股份的所有利润数据”），即代表不需要限定具体时间，此时**绝对不要**追问时间范围，请直接视为意图明确 (is_clear: true) 并拉取所有相关数据。
            2. 如果用户明确想要查询全市场或所有公司的数据，也**不要**追问公司名称。
            3. 只有在关键实体严重缺失导致无法写出有意义的SQL查询时，才将 is_clear 设为 false 并生成追问话术。

            请严格以 JSON 格式输出决策：
            {{
                "is_clear": true/false,
                "clarification_msg": "如果 is_clear 为 false，请生成用于向用户追问的话术（如：请问您查哪一年？）",
                "sql": "如果 is_clear 为 true，请生成 MySQL 查询语句。若涉及近几年趋势，务必加 ORDER BY report_period。表结构：{DB_SCHEMA}",
                "need_chart": true/false,
                "chart_type": "如果 need_chart 为 true，请从 'line', 'bar', 'pie' 中选择一种最合适的（趋势必选line），否则填 'none'",
                "chart_title": "图表标题（如：xx公司xx趋势）"
            }}
            """

            try:
                plan_res = self.llm.client.chat.completions.create(
                    model="deepseek-chat",
                    messages=[{"role": "user", "content": planning_prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.1
                ).choices[0].message.content
                plan = json.loads(plan_res)
            except Exception as e:
                plan = {"is_clear": False, "clarification_msg": f"解析失败: {e}", "sql": ""}

            # ---------------------------------------------------------
            # 步骤 2：执行动作 (追问 或 查库+画图+总结)
            # ---------------------------------------------------------
            if not plan.get("is_clear"):
                # 【意图澄清机制】
                reply_content = plan.get("clarification_msg", "请问您查询的具体维度是什么？")
                print(f"🤖 [意图澄清]: {reply_content}")

                answer_block.append({
                    "Q": current_q,
                    "A": {"content": reply_content}
                })
                dialogue_history.append(f"User: {current_q}")
                dialogue_history.append(f"Assistant: {reply_content}")

            else:
                # 【执行数据查询与生成机制】
                sql = plan.get("sql", "")
                final_sql = sql  # 记录最后一轮执行的SQL用于写入Excel
                print(f"🗄️ [执行SQL]: {sql}")

                db_data = []
                try:
                    with self.db.connection.cursor() as cursor:
                        cursor.execute(sql)
                        result = cursor.fetchall()
                        db_data = [{k: float(v) if hasattr(v, 'quantize') else v for k, v in row.items()} for row in
                                   result]
                except Exception as e:
                    db_data = f"查询报错: {e}"

                # 【自动画图机制】
                image_paths = []
                chart_type = plan.get("chart_type", "none")

                if chart_type in ['line', 'bar', 'pie'] and isinstance(db_data, list) and len(db_data) > 0:
                    img_name = f"{q_id}_{turn_idx + 1}.jpg"
                    path, format_zh = self.visualizer.generate_chart(
                        data=db_data,
                        chart_type=chart_type,
                        filename=img_name,
                        title=plan.get("chart_title", "数据分析")
                    )
                    if path:
                        image_paths.append(path)
                        final_chart_format = format_zh

                # 【生成数据分析结论】
                summary_prompt = f"""
                你是财务分析师。请基于以下查询出的真实数据回答问题，并总结数据特征（如趋势、最值等）。
                问题：{current_q}
                数据：{db_data}
                如果数据为空，请告知未查询到相关数据。只需输出正文文本。
                """
                try:
                    final_content = self.llm.client.chat.completions.create(
                        model="deepseek-chat",
                        messages=[{"role": "user", "content": summary_prompt}],
                        temperature=0.3
                    ).choices[0].message.content
                except Exception as e:
                    final_content = "分析生成失败。"

                print(f"🤖 [分析结论]: {final_content}")

                # 组装最后一轮或核心轮次的 JSON (无 references，因为任务二是结构化查询)
                answer_node = {"content": final_content}
                if image_paths:
                    answer_node["image"] = image_paths

                answer_block.append({
                    "Q": current_q,
                    "A": answer_node
                })
                dialogue_history.append(f"User: {current_q}")
                dialogue_history.append(f"Assistant: {final_content}")

        # >>> 返回符合附件7 表3 要求的格式 <<<
        return {
            "编号": q_id,
            "问题": question_json_str,
            "SQL 查询语句": final_sql if final_sql else "无",
            "图形格式": final_chart_format,
            "回答": json.dumps(answer_block, ensure_ascii=False, indent=2)
        }


if __name__ == "__main__":
    # 🚨 填入真实的 Key 和 密码
    MY_API_KEY = "你的DeepSeek_Key"
    MY_DB_PWD = "你的数据库密码"

    runner = OfficialTask2Runner(MY_API_KEY, MY_DB_PWD)

    # 自动读取任务二测试题库
    questions_file_path = os.path.join(project_root, "data", "test_questions", "附件4：问题汇总.xlsx")
    print(f"📥 正在读取任务二题库: {questions_file_path}")

    try:
        df_questions = pd.read_excel(questions_file_path)
        print(f"✅ 成功加载 {len(df_questions)} 道任务二测试题。\n")
    except Exception as e:
        print(f"❌ 读取文件失败，请确保附件4存放正确: {e}")
        sys.exit(1)

    results = []
    for index, row in df_questions.iterrows():
        q_id = str(row.get('编号', f'B100{index + 1}'))
        q_json = str(row.get('问题', ''))

        if not q_json.strip() or q_json == 'nan':
            continue

        res = runner.run_pipeline(q_id, q_json)
        results.append(res)

    # 一键导出为官方要求的 result_2.xlsx
    df_results = pd.DataFrame(results)
    excel_path = os.path.join(project_root, "result_2.xlsx")

    try:
        df_results.to_excel(excel_path, index=False)
        print(f"\n🎉 恭喜！任务二官方流水线全部执行完毕，图表已存入 result/ 目录！")
        print(f"📂 报告已保存至: {excel_path}")
    except PermissionError:
        fallback_path = os.path.join(project_root, "result_2_新生成.xlsx")
        df_results.to_excel(fallback_path, index=False)
        print(f"\n⚠️ 警告: 原文件被占用，已安全保存至备用文件: {fallback_path}")