import openai

class LLMService:
    def __init__(self, api_key, base_url="https://api.deepseek.com"):
        """
        初始化 DeepSeek API 客户端
        """
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url)

    def get_sql(self, prompt):
        """
        请求模型生成 SQL 语句
        """
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat", # 或者使用 deepseek-reasoner (R1)
                messages=[
                    {"role": "system", "content": "你是一个财务数据库专家，只负责输出纯 SQL 语句，不要有任何多余的解释或 Markdown 格式。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1 # 调低随机性，确保生成的 SQL 稳定
            )
            sql = response.choices[0].message.content.strip()
            # 清理可能存在的 Markdown 标签
            sql = sql.replace('```sql', '').replace('```', '').strip()
            return sql
        except Exception as e:
            print(f"❌ 调用 LLM 失败: {e}")
            return None

    def get_answer(self, question, data):
        """
        将数据库查出的冷冰冰的数据，转回温暖的自然语言回答
        """
        prompt = f"用户问题：{question}\n数据库查询结果：{data}\n请根据结果简洁、专业地回答用户。如果结果为空，请礼貌提示未查到相关信息。"
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception:
            return f"查询到结果为: {data}"