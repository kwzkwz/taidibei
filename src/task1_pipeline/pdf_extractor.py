import os
import sys
import re
import logging
import gc  # 新增：用于强制垃圾回收
from datetime import datetime
import pandas as pd
import pdfplumber
import traceback

# 动态获取项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(project_root)
from src.utils.db_connector import DatabaseConnector


class GeneralFinancialPipeline:
    def __init__(self, basic_info_path, db_password):
        self.log_file_path = self._setup_logger()
        self._log("🚀 正在初始化 [泰迪杯B题-任务一] 泛化解析与自动校验引擎...")
        self._log(f"📝 运行日志文件: {self.log_file_path}")
        self.code_to_abbr, self.abbr_to_code = self._build_mapping(basic_info_path)
        self.db = DatabaseConnector(password=db_password)
        self.page_window = 4
        self.number_pattern = re.compile(r'-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?')
        self.file_skip_keywords = ["摘要", "英文", "取消"]

        self.field_aliases = {
            "营业总收入": ["营业收入"],
            "归属于上市公司股东的净利润": ["归属于母公司所有者的净利润", "归属于母公司股东的净利润"],
            "扣除非经常性损益的净利润": ["归属于上市公司股东的扣除非经常性损益的净利润", "扣除非经常性损益后归属于母公司所有者的净利润"],
            "归属于上市公司股东的每股净资产": ["每股净资产", "归属于母公司所有者的每股净资产"],
            "基本每股收益": ["基本每股收益(元/股)", "基本每股收益（元/股）"],
            "加权平均净资产收益率": ["加权平均净资产收益率(%)", "加权平均净资产收益率（%）"],
            "营业成本": ["营业总成本", "营业成本(含税)", "营业成本（含税）"],
            "销售费用": ["销售及分销费用"],
            "管理费用": ["行政费用"],
            "研发费用": ["研究与开发费用", "研发支出"],
            "财务费用": ["财务费用(收益以“-”号填列)", "财务费用（收益以“-”号填列）"],
            "税金及附加": ["税金及附加(含消费税)", "税金及附加（含消费税）"],
            "营业利润": ["经营利润"],
            "净利润": ["净利润(净亏损以“-”号填列)", "净利润（净亏损以“-”号填列）"],
            "资产减值损失": ["资产减值损失(损失以“-”号填列)", "资产减值损失（损失以“-”号填列）"],
            "信用减值损失": ["信用减值损失(损失以“-”号填列)", "信用减值损失（损失以“-”号填列）"],
            "资产总计": ["总资产"],
            "应收账款": ["应收票据及应收账款", "应收票据和应收账款"],
            "存货": ["存货净额"],
            "应付账款": ["应付票据及应付账款", "应付票据和应付账款"],
            "负债合计": ["总负债"],
            "所有者权益合计": ["股东权益合计", "所有者权益(或股东权益)合计"],
            "经营活动产生的现金流量净额": ["经营活动产生的现金流量净额(元)", "经营活动产生的现金流量净额（元）"],
            "销售商品、提供劳务收到的现金": ["销售商品、提供劳务收到的现金(经营活动)", "销售商品、提供劳务收到的现金（经营活动）"],
            "投资活动产生的现金流量净额": ["投资活动现金流量净额"],
            "筹资活动产生的现金流量净额": ["筹资活动现金流量净额"],
            "现金及现金等价物净增加额": ["现金及现金等价物净增加额(减少额以“-”号填列)", "现金及现金等价物净增加额（减少额以“-”号填列）"]
        }

        # 最低覆盖阈值：低于阈值不入库，避免污染数据库
        self.min_coverage_thresholds = {
            "core_performance_indicators_sheet": 2,
            "income_sheet": 6,
            "balance_sheet": 5,
            "cash_flow_sheet": 4
        }

        # 需要做单位归一化的报表
        self.amount_tables = {"income_sheet", "balance_sheet", "cash_flow_sheet"}

        # 1. 严格对应官方附件3的精简字段映射表 (保证100%对齐)
        self.mappings = {
            "core_performance_indicators_sheet": {
                "基本每股收益": "eps", "营业总收入": "total_operating_revenue",
                "归属于上市公司股东的净利润": "net_profit_10k_yuan", "加权平均净资产收益率": "roe",
                "扣除非经常性损益的净利润": "net_profit_excl_non_recurring",
                "归属于上市公司股东的每股净资产": "net_asset_per_share",
                "每股经营活动产生的现金流量净额": "operating_cf_per_share"
            },
            "income_sheet": {
                "营业总收入": "total_operating_revenue", "营业成本": "operating_expense_cost_of_sales",
                "销售费用": "operating_expense_selling_expenses",
                "管理费用": "operating_expense_administrative_expenses",
                "研发费用": "operating_expense_rnd_expenses", "财务费用": "operating_expense_financial_expenses",
                "税金及附加": "operating_expense_taxes_and_surcharges", "营业利润": "operating_profit",
                "利润总额": "total_profit", "净利润": "net_profit",
                "资产减值损失": "asset_impairment_loss", "信用减值损失": "credit_impairment_loss",
                "其他收益": "other_income"
            },
            "balance_sheet": {
                "货币资金": "asset_cash_and_cash_equivalents", "应收账款": "asset_accounts_receivable",
                "存货": "asset_inventory", "在建工程": "asset_construction_in_progress",
                "资产总计": "asset_total_assets", "应付账款": "liability_accounts_payable",
                "合同负债": "liability_contract_liabilities", "短期借款": "liability_short_term_loans",
                "预收款项": "liability_advance_from_customers", "负债合计": "liability_total_liabilities",
                "未分配利润": "equity_unappropriated_profit", "所有者权益合计": "equity_total_equity"
            },
            "cash_flow_sheet": {
                "经营活动产生的现金流量净额": "operating_cf_net_amount",
                "销售商品、提供劳务收到的现金": "operating_cf_cash_from_sales",
                "投资活动产生的现金流量净额": "investing_cf_net_amount",
                "投资支付的现金": "investing_cf_cash_for_investments",
                "收回投资收到的现金": "investing_cf_cash_from_investment_recovery",
                "筹资活动产生的现金流量净额": "financing_cf_net_amount",
                "取得借款收到的现金": "financing_cf_cash_from_borrowing",
                "偿还债务支付的现金": "financing_cf_cash_for_debt_repayment",
                "现金及现金等价物净增加额": "net_cash_flow"
            }
        }

    def _setup_logger(self):
        logs_dir = os.path.join(project_root, "result", "logs")
        os.makedirs(logs_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file_path = os.path.join(logs_dir, f"task1_pipeline_{timestamp}.log")
        logger_name = f"task1_pipeline.{timestamp}.{id(self)}"

        self.logger = logging.getLogger(logger_name)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        for handler in list(self.logger.handlers):
            self.logger.removeHandler(handler)

        file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        self.logger.addHandler(file_handler)

        return log_file_path

    def _log(self, message, level="info"):
        print(message)
        log_method = getattr(self.logger, level, self.logger.info)
        log_method(message)

    def _normalize_filename(self, filename):
        return filename.replace(" ", "").replace("（", "(").replace("）", ")")

    def _should_skip_pdf(self, filename):
        normalized = self._normalize_filename(filename)
        return any(k in normalized for k in self.file_skip_keywords)

    def _score_pdf_file(self, filename):
        normalized = self._normalize_filename(filename)
        score = 0.0

        if any(k in normalized for k in ["年度报告", "半年度报告", "第一季度报告", "第三季度报告"]):
            score += 6
        if any(k in normalized for k in ["年报", "中报", "季报"]):
            score += 2
        if "全文" in normalized:
            score += 2

        if "公告" in normalized:
            score -= 3
        if any(k in normalized for k in ["修订", "更正"]):
            score -= 2

        # 极弱长度偏好，仅用于同分时稳定选择
        score += min(len(normalized), 120) / 1000.0
        return score

    def _build_processing_items(self, pdf_dir):
        all_files = sorted([f for f in os.listdir(pdf_dir) if f.lower().endswith(".pdf")])
        selected = {}
        skipped = []

        for filename in all_files:
            if self._should_skip_pdf(filename):
                skipped.append(filename)
                continue

            meta = self.parse_metadata(filename)
            # 对 600080_2024xxxx 这类无报告期关键词文件，读取 PDF 首页正文纠正报告期
            if self._is_ambiguous_period_filename(filename):
                pdf_path = os.path.join(pdf_dir, filename)
                meta = self._refine_meta_with_pdf_text(meta, pdf_path)

            key = (meta["stock_code"], meta["report_period"])
            score = self._score_pdf_file(filename)

            current_best = selected.get(key)
            if current_best is None or score > current_best["score"]:
                selected[key] = {"filename": filename, "meta": meta, "score": score}

        items = sorted(selected.values(), key=lambda x: (x["meta"]["stock_code"], x["meta"]["report_period"], x["filename"]))
        return all_files, skipped, items

    def _is_ambiguous_period_filename(self, filename):
        signals = ["一季度", "三季度", "半年度", "年度", "年报", "中报", "Q1", "Q3", "H1", "FY"]
        return not any(s in filename for s in signals)

    def _read_pdf_head_text(self, pdf_path, pages=3):
        try:
            chunks = []
            with pdfplumber.open(pdf_path) as pdf:
                for i in range(min(pages, len(pdf.pages))):
                    text = pdf.pages[i].extract_text() or ""
                    if text:
                        chunks.append(text)
                    pdf.pages[i].flush_cache()
            return "\n".join(chunks)
        except Exception:
            return ""

    def _infer_period_tag(self, text):
        if any(k in text for k in ["第一季度", "一季度报告", "第一季度报告"]):
            return "Q1"
        if any(k in text for k in ["半年度", "中期报告", "半年度报告"]):
            return "H1"
        if any(k in text for k in ["第三季度", "三季度报告", "第三季度报告"]):
            return "Q3"
        if any(k in text for k in ["年度报告", "年报"]):
            return "FY"
        return None

    def _refine_meta_with_pdf_text(self, meta, pdf_path):
        text = self._read_pdf_head_text(pdf_path)
        if not text:
            return meta

        period_tag = self._infer_period_tag(text)
        if not period_tag:
            return meta

        year_match = re.search(r'(20\d{2})', text)
        current_year = meta["report_period"][:4] if len(meta.get("report_period", "")) >= 4 else "2024"
        year = year_match.group(1) if year_match else current_year
        meta["report_period"] = f"{year}{period_tag}"
        return meta

    def _get_field_candidates(self, cn_key):
        candidates = [cn_key]
        candidates.extend(self.field_aliases.get(cn_key, []))
        return candidates

    def _extract_first_number(self, text):
        normalized = str(text)
        normalized = normalized.replace("（", "-").replace("）", "").replace("(", "-").replace(")", "")
        normalized = normalized.replace("，", ",").replace(" ", "")
        nums = self.number_pattern.findall(normalized)
        if not nums:
            return None
        try:
            return float(nums[0].replace(',', ''))
        except Exception:
            return None

    def _detect_unit_scale(self, text):
        if not text:
            return 1.0, "元"

        compact = re.sub(r'\s+', '', text)
        if "单位" not in compact:
            return 1.0, "元"

        unit_window = compact
        match = re.search(r'单位[:：]([\u4e00-\u9fa5A-Za-z%]+)', compact)
        if match:
            unit_window = match.group(1)

        if "亿元" in unit_window:
            return 1e8, "亿元"
        if "万元" in unit_window:
            return 1e4, "万元"
        if "千元" in unit_window:
            return 1e3, "千元"
        return 1.0, "元"

    def _normalize_data_units(self, data, table_name, unit_scale):
        if table_name not in self.amount_tables or unit_scale == 1.0:
            return data
        return {k: (v * unit_scale if isinstance(v, (int, float)) else v) for k, v in data.items()}

    def _is_small_value_allowed(self, en_key):
        return any(k in en_key for k in ['eps', 'roe', 'growth', 'per_share'])

    def _get_preferred_column_indices(self, table):
        current_keywords = ["本期", "本报告期", "本年", "本年累计", "期末", "本报告期末", "本期期末"]
        previous_keywords = ["上期", "上年", "去年", "年初", "期初", "上年同期", "上期期末", "上年末"]

        preferred = []
        header_rows = table[:3]
        for row in header_rows:
            if not row:
                continue
            for idx, cell in enumerate(row):
                if idx == 0:
                    continue
                cell_text = re.sub(r'\s+', '', str(cell or ''))
                if not cell_text:
                    continue
                has_current = any(k in cell_text for k in current_keywords)
                has_previous = any(k in cell_text for k in previous_keywords)
                if has_current and not has_previous:
                    preferred.append(idx)

        return sorted(set(preferred))

    def _build_ordered_value_cells(self, cells, preferred_indices):
        ordered = []
        for idx in preferred_indices:
            if idx < len(cells):
                ordered.append(cells[idx])

        for idx, cell in enumerate(cells[1:], start=1):
            if idx not in preferred_indices:
                ordered.append(cell)

        return ordered if ordered else cells[1:]

    def _extract_from_table_rows(self, page, field_map, extracted):
        tables = page.extract_tables() or []
        for table in tables:
            preferred_indices = self._get_preferred_column_indices(table)
            for row in table:
                if not row:
                    continue
                cells = [re.sub(r'\s+', '', str(c or '')) for c in row]
                if not any(cells):
                    continue
                row_text = ''.join(cells)

                for cn_key, en_key in field_map.items():
                    if en_key in extracted:
                        continue

                    candidates = self._get_field_candidates(cn_key)
                    if not any(c in row_text for c in candidates):
                        continue

                    candidate_values = self._build_ordered_value_cells(cells, preferred_indices) if len(cells) > 1 else [row_text]
                    val = None
                    for cell_text in candidate_values:
                        val = self._extract_first_number(cell_text)
                        if val is not None:
                            break

                    if val is None:
                        val = self._extract_first_number(row_text)

                    if val is None:
                        continue

                    if not self._is_small_value_allowed(en_key) and abs(val) < 10:
                        continue

                    extracted[en_key] = val

    def _build_mapping(self, path):
        """泛化读取路由表：自动跳过非表头行，自适应不同命名"""
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"未找到附件1文件: {path}")

            df_raw = pd.read_excel(path, header=None)
            header_idx = 0
            for i, row in df_raw.iterrows():
                if any('代码' in str(cell) for cell in row.values):
                    header_idx = i
                    break

            df = pd.read_excel(path, skiprows=header_idx)
            col_code = [c for c in df.columns if '代码' in str(c)][0]
            col_abbr = [c for c in df.columns if '简称' in str(c)][0]

            df[col_code] = df[col_code].astype(str).str.split('.').str[0].str.zfill(6)
            code_dict = pd.Series(df[col_abbr].values, index=df[col_code]).to_dict()
            self._log(f"✅ 路由加载就绪：成功映射 {len(code_dict)} 家企业代码")
            return code_dict, {v: k for k, v in code_dict.items()}
        except Exception as e:
            self._log(f"❌ 路由加载致命错误: {e}", "error")
            sys.exit(1)

    def parse_metadata(self, filename):
        """泛化解析文件名，提取股票代码、简称与报告期"""
        code_match = re.search(r'(\d{6})', filename)
        abbr_match = re.search(r'^([^：:_]+)', filename)
        year_match = re.search(r'(20\d{2})', filename)

        stock_code = code_match.group(1) if code_match else "000000"
        stock_abbr = self.code_to_abbr.get(stock_code, abbr_match.group(1) if abbr_match else "未知")

        if stock_code == "000000" and stock_abbr != "未知":
            stock_code = self.abbr_to_code.get(stock_abbr, "000000")

        # 核心修复：动态识别周期，不再全部硬编码为 FY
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

    # 【重要优化 1】: 将参数由 pdf_path 变更为直接接收 pdf 对象
    def extract_from_pdf(self, pdf, table_name):
        """核心解析引擎"""
        field_map = self.mappings.get(table_name, {})
        extracted = {}
        unit_scale = 1.0
        unit_label = "元"

        anchors = {
            "income_sheet": ["合并利润表", "利润表"],
            "balance_sheet": ["合并资产负债表", "资产负债表"],
            "cash_flow_sheet": ["合并现金流量表", "现金流量表"],
            "core_performance_indicators_sheet": ["主要财务数据", "主要会计数据", "主要会计数据和财务指标", "主要财务指标"]
        }

        try:
            target_pages = []
            # 第一遍扫描：寻找目标页
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text and any(anchor in text for anchor in anchors[table_name]):
                    target_pages.append(i)

                # 【防爆内存秘籍 1】: 清理文字坐标缓存！阅后即焚！
                page.flush_cache()

            if not target_pages:
                target_pages = list(range(min(len(pdf.pages), 25)))

            # 第二遍挖掘：提取数据
            for idx in target_pages:
                for offset in range(self.page_window):
                    if idx + offset >= len(pdf.pages):
                        continue

                    page = pdf.pages[idx + offset]
                    page_text = page.extract_text()
                    page_scale, page_unit_label = self._detect_unit_scale(page_text)
                    if page_scale > unit_scale:
                        unit_scale = page_scale
                        unit_label = page_unit_label

                    # 先用结构化表格抽取，解决“字段名与数值不在同一行”的漏提
                    self._extract_from_table_rows(page, field_map, extracted)

                    if page_text:
                        lines = page_text.split('\n')
                        for line in lines:
                            clean_line = re.sub(r'\s+', '', line)
                            numeric_line = clean_line.replace("（", "-").replace("）", "").replace("(", "-").replace(")", "")

                            for cn_key, en_key in field_map.items():
                                if en_key in extracted:
                                    continue

                                candidates = self._get_field_candidates(cn_key)
                                matched_key = next((k for k in candidates if k in clean_line), None)
                                if not matched_key:
                                    continue

                                # 优先取字段名之后的数字，避免抓到前置序号/年份
                                seg_start = clean_line.find(matched_key) + len(matched_key)
                                value_segment = numeric_line[seg_start:]
                                val = self._extract_first_number(value_segment)
                                if val is None:
                                    val = self._extract_first_number(numeric_line)

                                if val is None:
                                    continue

                                if not self._is_small_value_allowed(en_key) and abs(val) < 10:
                                    continue

                                extracted[en_key] = val
                                # print(f"      🎯 成功捕获 [{cn_key}]: {val}") # 建议关闭高频打印，减轻 PyCharm 负担

                    # 【防爆内存秘籍 2】: 提取完当前页，立即释放它的内存！
                    page.flush_cache()

                if len(extracted) >= len(field_map) * 0.5:
                    break

        except Exception as e:
            self._log(f"❌ 解析表单异常: {e}", "error")

        extracted = self._normalize_data_units(extracted, table_name, unit_scale)
        if table_name in self.amount_tables and unit_scale != 1.0 and extracted:
            self._log(f"   🔁 {table_name} 单位识别: {unit_label}，已统一换算为元")

        return extracted

    def _check_coverage(self, data, table_name):
        min_required = self.min_coverage_thresholds.get(table_name, 1)
        expected = len(self.mappings.get(table_name, {}))
        if len(data) < min_required:
            return False, f"覆盖率过低: {len(data)}/{expected}，低于阈值 {min_required}/{expected}"
        return True, "✅ 覆盖率校验通过"

    def validate_data(self, data, table_name):
        if table_name == "balance_sheet":
            asset = data.get("asset_total_assets")
            liability = data.get("liability_total_liabilities")
            if asset and liability and liability > asset:
                return False, f"逻辑异常: 负债({liability}) 大于 总资产({asset})"
        if table_name == "income_sheet":
            revenue = data.get("total_operating_revenue")
            net_profit = data.get("net_profit")
            if revenue and net_profit and net_profit > revenue * 5:
                return False, f"指标异常: 净利润({net_profit}) 远超 营收({revenue})"
        if len(data) == 0:
            return False, "未能提取到任何有效数据"
        return True, "✅ 一致性校验通过"

    def _build_upsert_sql(self, meta, data, table_name):
        full_data = {**meta, **data}
        cols = ", ".join(full_data.keys())
        placeholders = ", ".join(["%s"] * len(full_data))
        updates = ", ".join([f"{k}=VALUES({k})" for k in data.keys()])
        sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
        values = list(full_data.values())
        return sql, values

    def upsert_to_db(self, meta, data, table_name):
        sql, values = self._build_upsert_sql(meta, data, table_name)

        try:
            with self.db.connection.cursor() as cursor:
                cursor.execute(sql, values)
            self.db.connection.commit()
            self._log(f"   💾 {table_name} 数据已入库")
        except Exception as e:
            self._log(f"   ❌ 数据库写入失败: {e}", "error")

    def _upsert_batch_in_transaction(self, batch_payloads):
        if not batch_payloads:
            return 0, None, None

        try:
            with self.db.connection.cursor() as cursor:
                for payload in batch_payloads:
                    sql, values = self._build_upsert_sql(payload["meta"], payload["data"], payload["table_name"])
                    cursor.execute(sql, values)

            self.db.connection.commit()
            return len(batch_payloads), None, None
        except Exception as e:
            self.db.connection.rollback()
            failed_table = payload.get("table_name") if 'payload' in locals() else None
            return 0, e, failed_table

    def process_all_files(self, pdf_dir):
        self._log(f"\n================ 开始批量执行财报解析流水线 ================")
        all_files, skipped_files, processing_items = self._build_processing_items(pdf_dir)
        self._log(f"📦 检测到 {len(all_files)} 个 PDF，过滤 {len(skipped_files)} 个，去重后处理 {len(processing_items)} 个")

        stats = {
            table_name: {"success": 0, "failed": 0, "fields": 0, "expected": len(fields)}
            for table_name, fields in self.mappings.items()
        }

        file_stats = {
            "success_files": 0,
            "rolled_back_files": 0,
            "parse_failed_files": 0,
            "empty_valid_files": 0
        }

        for item in processing_items:
            filename = item["filename"]
            meta = item["meta"]
            self._log(f"\n📂 正在解析目标: {meta['stock_abbr']} [{meta['stock_code']}] - {meta['report_period']}")
            pdf_path = os.path.join(pdf_dir, filename)
            write_batch = []
            pending_success_tables = []

            try:
                # 【重要优化 2】: 每份文件只打开 1 次，将同一个 pdf 对象传给四次解析！
                with pdfplumber.open(pdf_path) as pdf:
                    for table_name in self.mappings.keys():
                        data = self.extract_from_pdf(pdf, table_name)
                        coverage = f"{len(data)}/{len(self.mappings[table_name])}"
                        self._log(f"   📊 {table_name} 提取覆盖: {coverage}")
                        is_valid, check_msg = self.validate_data(data, table_name)
                        if is_valid:
                            is_valid, check_msg = self._check_coverage(data, table_name)

                        stats[table_name]["fields"] += len(data)
                        if is_valid:
                            pending_success_tables.append(table_name)
                            write_batch.append({"meta": meta, "data": data, "table_name": table_name})
                        else:
                            stats[table_name]["failed"] += 1
                            self._log(f"   ⚠️ 校验驳回, 放弃入库: {check_msg}")

                # 单文件单事务：该文件所有通过校验的表要么全部写入，要么全部回滚
                success_count, tx_error, failed_table = self._upsert_batch_in_transaction(write_batch)
                if tx_error is None:
                    if success_count > 0:
                        file_stats["success_files"] += 1
                    else:
                        file_stats["empty_valid_files"] += 1

                    for table_name in pending_success_tables:
                        stats[table_name]["success"] += 1

                    for payload in write_batch:
                        self._log(f"   💾 {payload['table_name']} 数据已入库")
                else:
                    file_stats["rolled_back_files"] += 1
                    for table_name in pending_success_tables:
                        stats[table_name]["failed"] += 1

                    if failed_table:
                        self._log(f"   ❌ 事务回滚: 文件 [{filename}] 入库失败，失败表: {failed_table}，原因: {tx_error}", "error")
                    else:
                        self._log(f"   ❌ 事务回滚: 文件 [{filename}] 入库失败，原因: {tx_error}", "error")
            except Exception as e:
                file_stats["parse_failed_files"] += 1
                self._log(f"文件打开失败: {e}", "error")

            # 【防爆内存秘籍 3】: 每处理完一个大型文件，强制 Python 通知操作系统回收内存！
            gc.collect()

        self._log("\n================ 解析汇总 ================")
        self._log(
            f"文件级统计: 成功写入 {file_stats['success_files']} 个, "
            f"事务回滚 {file_stats['rolled_back_files']} 个, "
            f"解析失败 {file_stats['parse_failed_files']} 个, "
            f"无有效表可写入 {file_stats['empty_valid_files']} 个"
        )
        for table_name, table_stat in stats.items():
            total = table_stat["success"] + table_stat["failed"]
            avg = 0.0
            if total > 0 and table_stat["expected"] > 0:
                avg = table_stat["fields"] / (total * table_stat["expected"])
            self._log(
                f"{table_name}: 成功 {table_stat['success']} 次, 驳回 {table_stat['failed']} 次, "
                f"平均字段覆盖率 {avg:.1%}"
            )

        self._log(f"📁 详细日志已保存: {self.log_file_path}")


if __name__ == "__main__":
    INFO_PATH = os.path.join(project_root, "data", "basic_info",
                             "附件1：中药上市公司基本信息（截至到2025年12月22日）.xlsx")
    PDF_DIR = os.path.join(project_root, "data", "raw_pdfs")
    DB_PASSWORD = '123456'

    pipeline = GeneralFinancialPipeline(INFO_PATH, DB_PASSWORD)
    pipeline.process_all_files(PDF_DIR)