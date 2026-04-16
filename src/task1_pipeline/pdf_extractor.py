import os
import sys
import re
import pandas as pd
import pdfplumber
import traceback

# 动态获取项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(project_root)
from src.utils.db_connector import DatabaseConnector

class GeneralFinancialPipeline:
    def __init__(self, basic_info_path, db_password):
        print("🚀 正在初始化 [泰迪杯B题-任务一] 泛化解析与自动校验引擎...")
        self.code_to_abbr, self.abbr_to_code = self._build_mapping(basic_info_path)
        self.db = DatabaseConnector(password=db_password)

        # 1. 严格对应官方附件3的精简字段映射表 (保证100%对齐)
        self.mappings = {
            "core_performance_indicators_sheet"
            : {
                "基本每股收益": "eps"
                ,
                "营业总收入": "total_operating_revenue"
                ,
                "归属于上市公司股东的净利润": "net_profit_10k_yuan"
                ,
                "加权平均净资产收益率": "roe"
                ,
                "扣除非经常性损益的净利润": "net_profit_excl_non_recurring"
                ,
                "归属于上市公司股东的每股净资产": "net_asset_per_share"
                ,
                "每股经营活动产生的现金流量净额": "operating_cf_per_share"
            },
            "income_sheet"
            : {
                "营业总收入": "total_operating_revenue"
                ,
                "营业成本": "operating_expense_cost_of_sales"
                ,
                "销售费用": "operating_expense_selling_expenses"
                ,
                "管理费用": "operating_expense_administrative_expenses"
                ,
                "研发费用": "operating_expense_rnd_expenses"
                ,
                "财务费用": "operating_expense_financial_expenses"
                ,
                "税金及附加": "operating_expense_taxes_and_surcharges"
                ,
                "营业利润": "operating_profit"
                ,
                "利润总额": "total_profit"
                ,
                "净利润": "net_profit"
                ,
                "资产减值损失": "asset_impairment_loss"
                ,
                "信用减值损失": "credit_impairment_loss"
                ,
                "其他收益": "other_income"
            },
            "balance_sheet"
            : {
                "货币资金": "asset_cash_and_cash_equivalents"
                ,
                "应收账款": "asset_accounts_receivable"
                ,
                "存货": "asset_inventory"
                ,
                "在建工程": "asset_construction_in_progress"
                ,
                "资产总计": "asset_total_assets"
                ,
                "应付账款": "liability_accounts_payable"
                ,
                "合同负债": "liability_contract_liabilities"
                ,
                "短期借款": "liability_short_term_loans"
                ,
                "预收款项": "liability_advance_from_customers"
                ,
                "负债合计": "liability_total_liabilities"
                ,
                "未分配利润": "equity_unappropriated_profit"
                ,
                "所有者权益合计": "equity_total_equity"
            },
            "cash_flow_sheet"
            : {
                "经营活动产生的现金流量净额": "operating_cf_net_amount"
                ,
                "销售商品、提供劳务收到的现金": "operating_cf_cash_from_sales"
                ,
                "投资活动产生的现金流量净额": "investing_cf_net_amount"
                ,
                "投资支付的现金": "investing_cf_cash_for_investments"
                ,
                "收回投资收到的现金": "investing_cf_cash_from_investment_recovery"
                ,
                "筹资活动产生的现金流量净额": "financing_cf_net_amount"
                ,
                "取得借款收到的现金": "financing_cf_cash_from_borrowing"
                ,
                "偿还债务支付的现金": "financing_cf_cash_for_debt_repayment"
                ,
                "现金及现金等价物净增加额": "net_cash_flow"
            }
        }

    def _build_mapping(self, path):
        """泛化读取路由表：自动跳过非表头行，自适应不同命名"""
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"未找到附件1文件: {path}")

            df_raw = pd.read_excel(path, header=None)
            header_idx = 0
            # 自动探测真正的表头（包含“代码”字样）
            for i, row in df_raw.iterrows():
                if any('代码' in str(cell) for cell in row.values):
                    header_idx = i
                    break

            df = pd.read_excel(path, skiprows=header_idx)
            col_code = [c for c in df.columns if '代码' in str(c)][0]
            col_abbr = [c for c in df.columns if '简称' in str(c)][0]

            # 格式化股票代码为6位
            df[col_code] = df[col_code].astype(str).str.split('.').str[0].str.zfill(6)
            code_dict = pd.Series(df[col_abbr].values, index=df[col_code]).to_dict()
            print(f"✅ 路由加载就绪：成功映射 {len(code_dict)} 家企业代码")
            return code_dict, {v: k for k, v in code_dict.items()}
        except Exception as e:
            print(f"❌ 路由加载致命错误: {e}")
            sys.exit(1)  # 如果路由都加载失败，直接阻断运行

    def parse_metadata(self, filename):
        """泛化解析文件名，精准提取股票代码、简称与报告期"""
        code_match = re.search(r'(\d{6})', filename)
        abbr_match = re.search(r'^([^：:_]+)', filename)
        year_match = re.search(r'(20\d{2})', filename)

        stock_code = code_match.group(1) if code_match else "000000"
        stock_abbr = self.code_to_abbr.get(stock_code, abbr_match.group(1) if abbr_match else "未知")

        if stock_code == "000000" and stock_abbr != "未知":
            stock_code = self.abbr_to_code.get(stock_abbr, "000000")

        # 修复 Bug: 动态识别周期
        year = year_match.group(1) if year_match else "2024"
        if "一季度" in filename or "Q1" in filename:
            period = f"{year}Q1"
        elif "半年度" in filename or "中报" in filename or "H1" in filename:
            period = f"{year}H1"
        elif "三季度" in filename or "Q3" in filename:
            period = f"{year}Q3"
        elif "年度" in filename or "年报" in filename or "FY" in filename:
            period = f"{year}FY"
        else:
            period = f"{year}FY"  # 默认兜底

        return {"stock_code": stock_code, "stock_abbr": stock_abbr, "report_period": period}

    def extract_from_pdf(self, pdf_path, table_name):
        """核心解析引擎增强版：结合表格解析与自动单位换算"""
        field_map = self.mappings.get(table_name, {})
        extracted = {}

        anchors = {
            "income_sheet": ["合并利润表", "利润表"],
            "balance_sheet": ["合并资产负债表", "资产负债表"],
            "cash_flow_sheet": ["合并现金流量表", "现金流量表"],
            "core_performance_indicators_sheet": ["主要财务数据", "主要会计数据"]
        }

        try:
            with pdfplumber.open(pdf_path) as pdf:
                target_pages = []
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text()
                    # 规避目录页：如果一页包含太多 "......." 通常是目录
                    if text and any(a in text for a in anchors[table_name]) and text.count('.....') < 5:
                        target_pages.append(i)

                for idx in target_pages:
                    for offset in [0, 1]:
                        if idx + offset >= len(pdf.pages): continue
                        page = pdf.pages[idx + offset]
                        page_text = page.extract_text() or ""

                        # 核心升级 1：动态捕捉单位
                        unit_is_yuan = True
                        if "单位：万元" in page_text or "单位:万元" in page_text:
                            unit_is_yuan = False

                        # 核心升级 2：使用 extract_tables() 规避附注号干扰
                        tables = page.extract_tables()
                        for table in tables:
                            for row in table:
                                # 清洗空单元格
                                row = [str(cell).replace('\n', '').replace(' ', '') for cell in row if cell]
                                if len(row) < 2: continue  # 至少要有项目名和数字

                                header = row[0]
                                for cn_key, en_key in field_map.items():
                                    if en_key not in extracted and cn_key in header:
                                        # 遍历行内元素，寻找第一个长得像金额的数字（跳过像 '五、42' 这样的附注）
                                        for cell in row[1:]:
                                            # 去除千分位，提取纯数字
                                            clean_cell = re.sub(r'[^\d\.-]', '', cell)
                                            if clean_cell and clean_cell != '-' and clean_cell != '.':
                                                try:
                                                    val = float(clean_cell)

                                                    # 核心升级 3：根据数据库字段名，智能转换万元
                                                    # 如果 PDF 是“元”，但数据库字段写明了是万元 (包含 10k_yuan，或者根据附件3利润表都是万元)
                                                    needs_10k = '10k_yuan' in en_key or table_name in ['income_sheet',
                                                                                                       'balance_sheet',
                                                                                                       'cash_flow_sheet']
                                                    # 排除每股收益等不需要转万元的比率字段
                                                    if any(k in en_key for k in ['eps', 'roe', 'growth', 'per_share']):
                                                        needs_10k = False

                                                    if unit_is_yuan and needs_10k:
                                                        val = val / 10000.0
                                                    elif not unit_is_yuan and not needs_10k:
                                                        val = val * 10000.0  # 极少情况：PDF是万元，但数据库要求元

                                                    extracted[en_key] = round(val, 4)
                                                    print(f"      🎯 成功捕获 [{cn_key}]: {extracted[en_key]}")
                                                    break  # 找到了本期金额就跳出，忽略上期金额
                                                except ValueError:
                                                    continue

                        if len(extracted) >= len(field_map) * 0.4:
                            break
        except Exception as e:
            print(f"❌ 解析文档异常: {e}")

        return extracted

    def validate_data(self, data, table_name):
        """
        核心考点：数据入库前的自动化一致性校验
        返回 (is_valid, msg)
        """
        # 1. 资产负债表勾稽关系校验
        if table_name == "balance_sheet":
            asset = data.get("asset_total_assets")
            liability = data.get("liability_total_liabilities")
            if asset and liability:
                # 简单逻辑验证：负债绝不可能大于总资产
                if liability > asset:
                    return False, f"逻辑异常: 负债({liability}) 大于 总资产({asset})"

        # 2. 利润表合理性校验
        if table_name == "income_sheet":
            revenue = data.get("total_operating_revenue")
            net_profit = data.get("net_profit")
            if revenue and net_profit:
                # 极端异常校验：净利润远大于营业总收入通常意味着提取错位或单位不一致
                if net_profit > revenue * 5:
                    return False, f"指标异常: 净利润({net_profit}) 远超 营收({revenue})"

        # 3. 完整性校验：核心字段是否为空
        if len(data) == 0:
            return False, "未能提取到任何有效数据"

        return True, "✅ 一致性与逻辑校验通过"

    def upsert_to_db(self, meta, data, table_name):
        """执行 SQL 入库：支持断点续传（重复键更新）"""
        full_data = {**meta, **data}
        cols = ", ".join(full_data.keys())
        placeholders = ", ".join(["%s"] * len(full_data))

        updates = ", ".join([f"{k}=VALUES({k})" for k in data.keys()])
        sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"

        try:
            with self.db.connection.cursor() as cursor:
                cursor.execute(sql, list(full_data.values()))
            self.db.connection.commit()
            print(f"   💾 {table_name} 数据已安全入库")
        except Exception as e:
            print(f"   ❌ 数据库写入失败: {e}")

    def process_all_files(self, pdf_dir):
        """执行主控流水线"""
        print(f"\n================ 开始批量执行财报解析流水线 ================")
        valid_files = [f for f in os.listdir(pdf_dir) if f.endswith(".pdf")]

        for filename in valid_files:
            meta = self.parse_metadata(filename)
            print(f"\n📂 正在解析目标: {meta['stock_abbr']} [{meta['stock_code']}] - {meta['report_period']}")

            for table_name in self.mappings.keys():
                # 1. 自动提取
                data = self.extract_from_pdf(os.path.join(pdf_dir, filename), table_name)

                # 2. 自动校验
                is_valid, check_msg = self.validate_data(data, table_name)

                # 3. 按策略入库
                if is_valid:
                    self.upsert_to_db(meta, data, table_name)
                else:
                    print(f"   ⚠️ 校验驳回, 放弃入库: {check_msg}")


if __name__ == "__main__":
    # 配置真实数据目录
    INFO_PATH = os.path.join(project_root, "data", "basic_info", "附件1：中药上市公司基本信息（截至到2025年12月22日）.xlsx")
    PDF_DIR = os.path.join(project_root, "data", "raw_pdfs")

    # 【输入你的密码】
    DB_PASSWORD = '123456'

    pipeline = GeneralFinancialPipeline(INFO_PATH, DB_PASSWORD)
    pipeline.process_all_files(PDF_DIR)