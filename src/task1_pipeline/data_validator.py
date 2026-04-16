import logging

# 配置日志输出格式
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class DataValidator:
    def __init__(self, tolerance=5.0):
        """
        初始化数据质检员
        :param tolerance: 容差范围。财务报表在单位换算（如从元换算为万元）时，
                          由于四舍五入常会导致合计数与分项累加数存在微小差异。
                          设置 5.0 的容差可防止正常数据被误杀。
        """
        self.tolerance = tolerance

    def validate(self, table_name, data):
        """
        核心路由：根据表名分配不同的会计恒等式校验逻辑
        """
        if not data:
            return False, "❌ 数据为空，拦截入库"

        try:
            if table_name == "balance_sheet":
                return self._validate_balance_sheet(data)
            elif table_name == "cash_flow_sheet":
                return self._validate_cash_flow_sheet(data)
            elif table_name == "income_sheet":
                return self._validate_income_sheet(data)
            elif table_name == "core_performance_indicators_sheet":
                return self._validate_core_indicators(data)
            else:
                return True, "✅ 无专属校验规则，默认放行"
        except Exception as e:
            logging.error(f"校验过程发生异常: {e}")
            return False, f"❌ 校验逻辑崩溃: {e}"

    def _check_equation(self, left_value, right_value, rule_name):
        """
        通用等式校验器
        """
        diff = abs(left_value - right_value)
        if diff > self.tolerance:
            return False, f"❌ [{rule_name}] 校验失败: 差值 {diff:.2f} 超出容差范围 {self.tolerance}"
        return True, f"✅ [{rule_name}] 校验通过"

    def _validate_balance_sheet(self, data):
        """
        资产负债表校验：运用最经典的会计恒等式
        资产总计 = 负债合计 + 所有者权益合计
        """
        if "asset_total_assets" in data and "liability_total_liabilities" in data and "equity_total_equity" in data:
            assets = float(data["asset_total_assets"])
            liabilities = float(data["liability_total_liabilities"])
            equity = float(data["equity_total_equity"])

            is_valid, msg = self._check_equation(assets, liabilities + equity, "资产=负债+权益")
            if not is_valid:
                return False, msg

        # 极值与常识校验
        if "asset_liability_ratio" in data:
            ratio = float(data["asset_liability_ratio"])
            if ratio < 0 or ratio > 200:
                return False, f"❌ 资产负债率({ratio}%) 存在极值异常，涉嫌提取错误"

        return True, "✅ 资产负债表多维校验通过"

    def _validate_cash_flow_sheet(self, data):
        """
        现金流量表校验
        净现金流 ≈ 经营现金流净额 + 投资现金流净额 + 筹资现金流净额
        """
        required_keys = ["net_cash_flow", "operating_cf_net_amount", "investing_cf_net_amount",
                         "financing_cf_net_amount"]
        if all(k in data for k in required_keys):
            total_calculated = (
                    float(data["operating_cf_net_amount"]) +
                    float(data["investing_cf_net_amount"]) +
                    float(data["financing_cf_net_amount"])
            )

            # 注：实务中还有“汇率变动对现金的影响”，提取时如果漏了这部分，会导致严格等式不平。
            # 因此这里将容差适当放大，主要防范“数量级提取错误”（比如错把元当万元）
            diff = abs(float(data["net_cash_flow"]) - total_calculated)
            if diff > self.tolerance * 100:
                return False, f"❌ 现金流钩稽关系异常: 差额 {diff:.2f} 过大，大概率发生错行提取"

        return True, "✅ 现金流量表钩稽关系校验通过"

    def _validate_income_sheet(self, data):
        """
        利润表校验
        """
        # 营业总收入不能为负常识校验
        if data.get("total_operating_revenue", 1) < 0:
            return False, "❌ 营业总收入为负数，违反财务常识"

        # 利润逻辑校验：通常净利润应小于或等于利润总额 (少数退税情况除外)
        if "total_profit" in data and "net_profit" in data:
            if float(data["net_profit"]) > float(data["total_profit"]) + self.tolerance * 10:
                logging.warning("⚠️ 净利润显著大于利润总额，可能是提取了特殊的退税抵扣年份")

        return True, "✅ 利润表常识校验通过"

    def _validate_core_indicators(self, data):
        """
        核心指标表校验
        """
        # 毛利率、净利率极值拦截（防范把小数当成百分比，或者 OCR 识别错位）
        for margin in ["gross_profit_margin", "net_profit_margin"]:
            if margin in data:
                val = float(data[margin])
                if val < -5000 or val > 5000:
                    return False, f"❌ {margin} 取值({val}%)极度畸形，拦截入库"

        return True, "✅ 核心业绩指标校验通过"


# 测试用例
if __name__ == "__main__":
    validator = DataValidator()

    # 模拟一组完美的资产负债表数据
    good_balance_data = {
        "asset_total_assets": 1000.5,
        "liability_total_liabilities": 400.2,
        "equity_total_equity": 600.3,  # 400.2 + 600.3 = 1000.5
        "asset_liability_ratio": 40.0
    }

    # 模拟一组提取错位（少了个零）的脏数据
    bad_balance_data = {
        "asset_total_assets": 1000.5,
        "liability_total_liabilities": 40.02,  # 错误提取
        "equity_total_equity": 600.3
    }

    print("--- 优良数据测试 ---")
    is_valid, msg = validator.validate("balance_sheet", good_balance_data)
    print(msg)

    print("\n--- 脏数据拦截测试 ---")
    is_valid, msg = validator.validate("balance_sheet", bad_balance_data)
    print(msg)