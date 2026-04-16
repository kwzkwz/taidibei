# ==========================================
# 📊 核心资产：全量映射的数据库 Schema (已与 reset_db.py 全量对齐)
# ==========================================
# 注意：本文件作为 Schema 字典，供 LLM 在生成 SQL 时参考。
# 字段说明包含了单位和业务含义，有助于 LLM 准确理解用户意图并生成高精度 SQL。

DB_SCHEMA = """
表名: core_performance_indicators_sheet (核心业绩指标表)
字段说明: 
  - stock_code: 股票代码
  - stock_abbr: 股票简称
  - eps: 每股收益(元)
  - total_operating_revenue: 营业总收入(万元)
  - operating_revenue_yoy_growth: 营收同比增速(小数格式，如0.15表示15%)
  - operating_revenue_qoq_growth: 营收环比增速
  - net_profit_10k_yuan: 净利润(万元)
  - net_profit_yoy_growth: 净利润同比增速
  - net_profit_qoq_growth: 净利润环比增速
  - net_asset_per_share: 每股净资产
  - roe: 净资产收益率
  - operating_cf_per_share: 每股经营现金流
  - net_profit_excl_non_recurring: 扣除非经常性损益后的净利润(万元)
  - net_profit_excl_non_recurring_yoy: 扣非净利润同比增速
  - gross_profit_margin: 销售毛利率
  - net_profit_margin: 销售净利率
  - roe_weighted_excl_non_recurring: 扣非加权ROE
  - report_period: 报告期 (如 '2024FY', '2024Q3')
  - report_year: 报告年份 (整数)

表名: income_sheet (利润表)
字段说明:
  - stock_code: 股票代码
  - stock_abbr: 股票简称
  - net_profit: 净利润(万元)
  - net_profit_yoy_growth: 净利润同比增速
  - other_income: 其他收益
  - total_operating_revenue: 营业总收入(万元)
  - operating_revenue_yoy_growth: 营收同比增速
  - operating_expense_cost_of_sales: 营业成本
  - operating_expense_selling_expenses: 销售费用
  - operating_expense_administrative_expenses: 管理费用
  - operating_expense_financial_expenses: 财务费用
  - operating_expense_rnd_expenses: 研发费用
  - operating_expense_taxes_and_surcharges: 税金及附加
  - total_operating_expenses: 营业总成本
  - operating_profit: 营业利润
  - total_profit: 利润总额
  - asset_impairment_loss: 资产减值损失
  - credit_impairment_loss: 信用减值损失
  - report_period: 报告期
  - report_year: 报告年份

表名: balance_sheet (资产负债表)
字段说明:
  - stock_code: 股票代码
  - stock_abbr: 股票简称
  - asset_cash_and_cash_equivalents: 货币资金
  - asset_accounts_receivable: 应收账款
  - asset_inventory: 存货
  - asset_construction_in_progress: 在建工程
  - asset_total_assets: 资产总计
  - asset_total_assets_yoy_growth: 总资产同比增速
  - liability_accounts_payable: 应付账款
  - liability_advance_from_customers: 预收款项
  - liability_total_liabilities: 负债合计
  - liability_total_liabilities_yoy_growth: 总负债同比增速
  - liability_contract_liabilities: 合同负债
  - liability_short_term_loans: 短期借款
  - asset_liability_ratio: 资产负债率
  - equity_unappropriated_profit: 未分配利润
  - equity_total_equity: 所有者权益合计
  - report_period: 报告期
  - report_year: 报告年份

表名: cash_flow_sheet (现金流量表)
字段说明:
  - stock_code: 股票代码
  - stock_abbr: 股票简称
  - net_cash_flow: 现金及现金等价物净增加额
  - net_cash_flow_yoy_growth: 净现金流同比增速
  - operating_cf_net_amount: 经营活动产生的现金流量净额
  - operating_cf_ratio_of_net_cf: 经营现金流占净现金流比率
  - operating_cf_cash_from_sales: 销售商品提供劳务收到的现金
  - investing_cf_net_amount: 投资活动产生的现金流量净额
  - investing_cf_ratio_of_net_cf: 投资现金流占净现金流比率
  - investing_cf_cash_for_investments: 投资支付的现金
  - investing_cf_cash_from_investment_recovery: 收回投资收到的现金
  - financing_cf_cash_from_borrowing: 取得借款收到的现金
  - financing_cf_cash_for_debt_repayment: 偿还债务支付的现金
  - financing_cf_net_amount: 筹资活动产生的现金流量净额
  - financing_cf_ratio_of_net_cf: 筹资现金流占净现金流比率
  - report_period: 报告期
  - report_year: 报告年份
"""