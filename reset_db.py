import sys
import os
import pymysql


def reset():
    db_pwd = '123456'  # ⚠️ 记得修改

    try:
        connection = pymysql.connect(
            host='127.0.0.1', user='root', password=db_pwd, database='taidi', charset='utf8mb4'
        )
        cursor = connection.cursor()

        print("正在清理旧表...")
        for table in ['core_performance_indicators_sheet', 'income_sheet', 'balance_sheet', 'cash_flow_sheet']:
            cursor.execute(f"DROP TABLE IF EXISTS {table}")

        print("正在严格按照最新全量截图建立标准数据库...")

        # 1. 核心业绩指标表 (全量)
        cursor.execute("""
            CREATE TABLE core_performance_indicators_sheet (
                serial_number INT AUTO_INCREMENT PRIMARY KEY,
                stock_code VARCHAR(20) NOT NULL,
                stock_abbr VARCHAR(50),
                eps DECIMAL(10, 4),
                total_operating_revenue DECIMAL(20, 2),
                operating_revenue_yoy_growth DECIMAL(10, 4),
                operating_revenue_qoq_growth DECIMAL(10, 4),
                net_profit_10k_yuan DECIMAL(20, 2),
                net_profit_yoy_growth DECIMAL(10, 4),
                net_profit_qoq_growth DECIMAL(10, 4),
                net_asset_per_share DECIMAL(10, 4),
                roe DECIMAL(10, 4),
                operating_cf_per_share DECIMAL(10, 4),
                net_profit_excl_non_recurring DECIMAL(20, 2),
                net_profit_excl_non_recurring_yoy DECIMAL(10, 4),
                gross_profit_margin DECIMAL(10, 4),
                net_profit_margin DECIMAL(10, 4),
                roe_weighted_excl_non_recurring DECIMAL(10, 4),
                report_period VARCHAR(20) NOT NULL,
                report_year INT,
                UNIQUE KEY idx_report (stock_code, report_period)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)

        # 2. 利润表 (全量)
        cursor.execute("""
            CREATE TABLE income_sheet (
                serial_number INT AUTO_INCREMENT PRIMARY KEY,
                stock_code VARCHAR(20) NOT NULL,
                stock_abbr VARCHAR(50),
                net_profit DECIMAL(20, 2),
                net_profit_yoy_growth DECIMAL(10, 4),
                other_income DECIMAL(20, 2),
                total_operating_revenue DECIMAL(20, 2),
                operating_revenue_yoy_growth DECIMAL(10, 4),
                operating_expense_cost_of_sales DECIMAL(20, 2),
                operating_expense_selling_expenses DECIMAL(20, 2),
                operating_expense_administrative_expenses DECIMAL(20, 2),
                operating_expense_financial_expenses DECIMAL(20, 2),
                operating_expense_rnd_expenses DECIMAL(20, 2),
                operating_expense_taxes_and_surcharges DECIMAL(20, 2),
                total_operating_expenses DECIMAL(20, 2),
                operating_profit DECIMAL(20, 2),
                total_profit DECIMAL(20, 2),
                asset_impairment_loss DECIMAL(20, 2),
                credit_impairment_loss DECIMAL(20, 2),
                report_period VARCHAR(20) NOT NULL,
                report_year INT,
                UNIQUE KEY idx_report (stock_code, report_period)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)

        # 3. 资产负债表 (全量)
        cursor.execute("""
            CREATE TABLE balance_sheet (
                serial_number INT AUTO_INCREMENT PRIMARY KEY,
                stock_code VARCHAR(20) NOT NULL,
                stock_abbr VARCHAR(50),
                asset_cash_and_cash_equivalents DECIMAL(20, 2),
                asset_accounts_receivable DECIMAL(20, 2),
                asset_inventory DECIMAL(20, 2),
                asset_construction_in_progress DECIMAL(20, 2),
                asset_total_assets DECIMAL(20, 2),
                asset_total_assets_yoy_growth DECIMAL(10, 4),
                liability_accounts_payable DECIMAL(20, 2),
                liability_advance_from_customers DECIMAL(20, 2),
                liability_total_liabilities DECIMAL(20, 2),
                liability_total_liabilities_yoy_growth DECIMAL(10, 4),
                liability_contract_liabilities DECIMAL(20, 2),
                liability_short_term_loans DECIMAL(20, 2),
                asset_liability_ratio DECIMAL(10, 4),
                equity_unappropriated_profit DECIMAL(20, 2),
                equity_total_equity DECIMAL(20, 2),
                report_period VARCHAR(20) NOT NULL,
                report_year INT,
                UNIQUE KEY idx_report (stock_code, report_period)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)

        # 4. 现金流量表 (全量)
        cursor.execute("""
            CREATE TABLE cash_flow_sheet (
                serial_number INT AUTO_INCREMENT PRIMARY KEY,
                stock_code VARCHAR(20) NOT NULL,
                stock_abbr VARCHAR(50),
                net_cash_flow DECIMAL(20, 2),
                net_cash_flow_yoy_growth DECIMAL(10, 4),
                operating_cf_net_amount DECIMAL(20, 2),
                operating_cf_ratio_of_net_cf DECIMAL(10, 4),
                operating_cf_cash_from_sales DECIMAL(20, 2),
                investing_cf_net_amount DECIMAL(20, 2),
                investing_cf_ratio_of_net_cf DECIMAL(10, 4),
                investing_cf_cash_for_investments DECIMAL(20, 2),
                investing_cf_cash_from_investment_recovery DECIMAL(20, 2),
                financing_cf_cash_from_borrowing DECIMAL(20, 2),
                financing_cf_cash_for_debt_repayment DECIMAL(20, 2),
                financing_cf_net_amount DECIMAL(20, 2),
                financing_cf_ratio_of_net_cf DECIMAL(10, 4),
                report_period VARCHAR(20) NOT NULL,
                report_year INT,
                UNIQUE KEY idx_report (stock_code, report_period)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)

        connection.commit()
        connection.close()
        print("🎉 完美！数据库已严格按照全部 4 张截图的完整字段对齐并重置成功！")

    except Exception as e:
        print(f"❌ 运行出错: {e}")


if __name__ == "__main__":
    reset()