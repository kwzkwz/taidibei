import os
import matplotlib.pyplot as plt
import pandas as pd
import logging

# ==========================================
# 解决 matplotlib 中文显示乱码及负号显示问题
# ==========================================
# 优先尝试 Windows 常见的微软雅黑或黑体，兼容 Mac 的 Arial Unicode MS
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False


class FinancialVisualizer:
    def __init__(self, output_dir="result"):
        """
        初始化可视化引擎
        :param output_dir: 图表保存的相对目录，默认为项目根目录下的 result 文件夹
        """
        # 动态获取项目根目录，确保 result 文件夹建在最外层
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.output_path = os.path.join(project_root, output_dir)

        # 如果 result 文件夹不存在，则自动创建
        if not os.path.exists(self.output_path):
            os.makedirs(self.output_path)
            logging.info(f"📁 已自动创建图表输出目录: {self.output_path}")

    def generate_chart(self, data, chart_type, filename, title="财务数据分析图", x_col=None, y_col=None):
        """
        核心绘图路由
        :param data: 从数据库查询出的结果列表 (List of Dicts)
        :param chart_type: 图表类型 ('line', 'bar', 'pie')
        :param filename: 保存的文件名 (如 'B1002_1.jpg')
        :param title: 图表标题
        :param x_col: 用作 X 轴的字典键 (如果为空，默认取字典的第一个键)
        :param y_col: 用作 Y 轴的字典键 (如果为空，默认取字典的第二个键)
        :return: 保存后的相对路径，失败返回 None
        """
        if not data or len(data) == 0:
            logging.warning("⚠️ 绘图数据为空，跳过可视化。")
            return None

        # 将字典列表转化为 Pandas DataFrame 以便快速绘图
        df = pd.DataFrame(data)

        # 如果未指定轴列，自动推断（通常第一个是分类/时间，第二个是数值）
        if not x_col and len(df.columns) >= 1:
            x_col = df.columns[0]
        if not y_col and len(df.columns) >= 2:
            y_col = df.columns[1]

        # 设置画布大小和清晰度
        plt.figure(figsize=(10, 6), dpi=150)

        try:
            if chart_type == 'line':
                self._draw_line(df, x_col, y_col, title)
            elif chart_type == 'bar':
                self._draw_bar(df, x_col, y_col, title)
            elif chart_type == 'pie':
                self._draw_pie(df, x_col, y_col, title)
            else:
                logging.warning(f"⚠️ 不支持的图表类型: {chart_type}，默认降级为柱状图。")
                self._draw_bar(df, x_col, y_col, title)

            # 优化布局，防止标签被截断
            plt.tight_layout()

            # 拼装最终保存路径
            save_path = os.path.join(self.output_path, filename)
            plt.savefig(save_path)
            plt.close()  # 释放内存

            logging.info(f"📊 成功生成图表: {filename}")
            # 按照官方要求返回相对路径
            return f"./result/{filename}"

        except Exception as e:
            logging.error(f"❌ 图表生成失败: {e}")
            plt.close()
            return None

    def _draw_line(self, df, x_col, y_col, title):
        """绘制折线图 (适合时序趋势)"""
        plt.plot(df[x_col], df[y_col], marker='o', linestyle='-', color='#4F46E5', linewidth=2, markersize=8)
        plt.title(title, fontsize=16, fontweight='bold', pad=15)
        plt.xlabel(x_col, fontsize=12)
        plt.ylabel(y_col, fontsize=12)
        plt.grid(True, linestyle='--', alpha=0.6)

        # 在节点上标注具体数值
        for x, y in zip(df[x_col], df[y_col]):
            plt.text(x, y, f'{y:.2f}', ha='center', va='bottom', fontsize=10)

    def _draw_bar(self, df, x_col, y_col, title):
        """绘制柱状图 (适合横向对比，如Top10)"""
        bars = plt.bar(df[x_col], df[y_col], color='#10B981', alpha=0.8, width=0.6)
        plt.title(title, fontsize=16, fontweight='bold', pad=15)
        plt.xlabel(x_col, fontsize=12)
        plt.ylabel(y_col, fontsize=12)
        plt.xticks(rotation=45, ha='right')  # 如果 X 轴文字长，自动倾斜
        plt.grid(axis='y', linestyle='--', alpha=0.6)

        # 柱顶标注数值
        for bar in bars:
            yval = bar.get_height()
            plt.text(bar.get_x() + bar.get_width() / 2, yval, f'{yval:.2f}', ha='center', va='bottom', fontsize=10)

    def _draw_pie(self, df, x_col, y_col, title):
        """绘制饼图 (适合占比分析)"""
        plt.pie(df[y_col], labels=df[x_col], autopct='%1.1f%%', startangle=140, colors=plt.cm.Pastel1.colors)
        plt.title(title, fontsize=16, fontweight='bold', pad=15)
        plt.axis('equal')  # 保证画出来是正圆


# ================= 单元测试 =================
if __name__ == "__main__":
    visualizer = FinancialVisualizer()

    # 模拟从数据库查出来的近三年利润数据
    mock_data = [
        {"report_period": "2023FY", "net_profit": 150.5},
        {"report_period": "2024FY", "net_profit": 230.2},
        {"report_period": "2025Q3", "net_profit": 310.8}
    ]

    # 测试绘制折线图
    path1 = visualizer.generate_chart(
        data=mock_data,
        chart_type="line",
        filename="B1002_1.jpg",
        title="某公司近三年净利润趋势分析"
    )
    print(f"测试1结果路径: {path1}")