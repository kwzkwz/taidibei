import streamlit as st
import os
import sys
import json
import pandas as pd

# 确保能找到 src 目录
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_root)

from src.utils.db_connector import DatabaseConnector
from src.utils.llm_api import LLMService
from src.task2_assistant.text_to_sql import DB_SCHEMA
from src.task2_assistant.visualizer import FinancialVisualizer

# ==========================================
# 🎨 页面基础配置
# ==========================================
st.set_page_config(page_title="泰迪杯B题 - 智能问数助手", page_icon="🤖", layout="wide")
st.title("📊 上市公司财报「智能问数」助手")
st.markdown("---")

# ==========================================
# ⚙️ 侧边栏：系统配置与状态
# ==========================================
with st.sidebar:
    st.header("⚙️ 系统配置")
    api_key = st.text_input("DeepSeek API Key", type="password", placeholder="输入你的API Key...")
    db_pwd = st.text_input("MySQL 数据库密码", type="password", placeholder="输入你的数据库密码...")

    if st.button("🔄 清空历史对话"):
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.markdown("### 🏆 核心技术栈")
    st.markdown("- **大模型**: DeepSeek Chat")
    st.markdown("- **解析架构**: 动态 Schema 路由")
    st.markdown("- **可视化**: Matplotlib 自适应引擎")
    st.markdown("- **数据库**: MySQL 8.0")

# ==========================================
# 🧠 核心会话状态初始化
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant",
                                  "content": "您好！我是您的智能财务分析助手。您可以问我关于上市公司财报的任何问题，例如：\n- *华润三九2024年的净利润是多少？*\n- *帮我画出华润三九近三年的营收趋势图。*"}]

# 展示历史对话
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "image" in msg:
            st.image(msg["image"], caption="自动生成的数据可视化图表")

# ==========================================
# 💬 对话交互核心逻辑
# ==========================================
if prompt := st.chat_input("请输入您想查询的财务问题..."):
    # 1. 检查配置
    if not api_key or not db_pwd:
        st.warning("⚠️ 请先在左侧边栏填写 API Key 和 数据库密码！")
        st.stop()

    # 2. 将用户输入上屏
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 3. 处理核心逻辑
    with st.chat_message("assistant"):
        with st.spinner("🧠 智能体正在分析意图并生成 SQL..."):
            try:
                # 初始化服务
                llm = LLMService(api_key=api_key)
                db = DatabaseConnector(password=db_pwd)
                visualizer = FinancialVisualizer(output_dir="result")

                # 构建最近3轮对话作为上下文
                history_str = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages[-4:-1]])

                # 高阶 Prompt 调度
                planning_prompt = f"""
                你是一个财报智能问数助手。
                历史对话：{history_str}
                当前问题：{prompt}

                请严格以 JSON 格式输出决策：
                {{
                    "is_clear": true/false,
                    "clarification_msg": "如果意图不明确(如缺年份)，请生成追问话术",
                    "sql": "如果意图明确，基于以下Schema生成MySQL查询：{DB_SCHEMA}",
                    "need_chart": true/false,
                    "chart_type": "从 'line', 'bar', 'pie', 'none' 中选一",
                    "chart_title": "图表标题"
                }}
                """

                plan_res = llm.client.chat.completions.create(
                    model="deepseek-chat",
                    messages=[{"role": "user", "content": planning_prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.1
                ).choices[0].message.content
                plan = json.loads(plan_res)

                # 分支 1：需要澄清意图
                if not plan.get("is_clear"):
                    reply = plan.get("clarification_msg", "请问您想查询具体的年份或公司是？")
                    st.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})

                # 分支 2：意图明确，开始查库和画图
                else:
                    sql = plan.get("sql", "")
                    with st.expander("🛠️ 查看智能生成的 SQL 语句"):
                        st.code(sql, language="sql")

                    # 执行 SQL
                    with db.connection.cursor() as cursor:
                        cursor.execute(sql)
                        result = cursor.fetchall()
                        db_data = [{k: float(v) if hasattr(v, 'quantize') else v for k, v in row.items()} for row in
                                   result]

                    with st.expander("🗄️ 查看数据库返回的原始数据"):
                        st.json(db_data)

                    # 自动绘图
                    img_path = None
                    if plan.get("need_chart") and db_data:
                        img_filename = f"UI_temp_{len(st.session_state.messages)}.jpg"
                        path, _ = visualizer.generate_chart(
                            data=db_data,
                            chart_type=plan.get("chart_type", "bar"),
                            filename=img_filename,
                            title=plan.get("chart_title", "数据分析")
                        )
                        if path:
                            img_path = os.path.join(project_root, "result", img_filename)

                    # 总结数据结论
                    summary_prompt = f"你是专业分析师。基于数据 {db_data} 回答问题：{prompt}。直接给出分析文本，不要多余格式。"
                    final_reply = llm.client.chat.completions.create(
                        model="deepseek-chat",
                        messages=[{"role": "user", "content": summary_prompt}],
                        temperature=0.3
                    ).choices[0].message.content

                    # 渲染结果
                    st.markdown(final_reply)
                    msg_obj = {"role": "assistant", "content": final_reply}

                    if img_path and os.path.exists(img_path):
                        st.image(img_path, caption="自动生成的数据可视化图表")
                        msg_obj["image"] = img_path

                    st.session_state.messages.append(msg_obj)

            except Exception as e:
                error_msg = f"❌ 系统在处理时遇到问题：{e}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})