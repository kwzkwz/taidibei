import os
import sys

# 动态获取项目根目录 (即 TeddyCup_2026_B)
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(project_root)

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
# 🚨 这里的 import 已经替换为最新的官方推荐库，告别报错与警告
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

# 🚨 精准定位：指向 data/reports_rag
PDF_FOLDER = os.path.join(project_root, "data", "reports_rag")
DB_DIR = os.path.join(project_root, "chroma_db")


def build_vector_database():
    print("🚀 正在启动 RAG 知识库构建引擎...")

    if not os.path.exists(PDF_FOLDER):
        print(f"❌ 找不到 PDF 文件夹: {PDF_FOLDER}")
        return

    documents = []
    # 1. 遍历并加载 PDF
    for file in os.listdir(PDF_FOLDER):
        if file.endswith(".pdf"):
            file_path = os.path.join(PDF_FOLDER, file)
            print(f"📂 正在读取研报: {file}")
            try:
                loader = PyPDFLoader(file_path)
                documents.extend(loader.load())
            except Exception as e:
                print(f"⚠️ 读取 {file} 时出错: {e}")

    if not documents:
        print("⚠️ 文件夹内没有找到任何 PDF 文件。")
        return

    print(f"✅ 成功加载了 {len(documents)} 页 PDF 内容。")

    # 2. 智能切片 (Chunking)
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=["\n\n", "\n", "。", "！", "？", "，", "、", ""]
    )
    chunks = text_splitter.split_documents(documents)
    print(f"✂️ 研报已切分为 {len(chunks)} 个知识碎片。")

    # 3. 向量化并持久化存储 (使用最新版 HuggingFaceEmbeddings)
    print("🧠 正在进行文本向量化 (首次运行需要下载模型，大概1-2分钟，请耐心等待)...")
    embeddings = HuggingFaceEmbeddings(model_name="BAAI/bge-small-zh-v1.5")

    vector_db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=DB_DIR
    )

    print(f"🎉 完美！RAG 知识库已成功建立并保存在: {DB_DIR}")


if __name__ == "__main__":
    build_vector_database()