import pymysql
import traceback


class DatabaseConnector:
    def __init__(self, host='127.0.0.1', user='root', password='YOUR_PASSWORD', database='taidi'):
        """
        初始化数据库连接
        """
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.connection = self.connect()

    def connect(self):
        """建立连接并自动创建目标数据库（如果不存在）"""
        try:
            # 第一步：先连接 MySQL 基础服务，确保数据库存在
            temp_conn = pymysql.connect(host=self.host, user=self.user, password=self.password)
            with temp_conn.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS {self.database} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            temp_conn.commit()
            temp_conn.close()

            # 第二步：正式连接到我们创建的 teddy_b_finance 数据库
            conn = pymysql.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor
            )
            print(f"✅ 成功连接到 MySQL 数据库: {self.database}")
            return conn
        except Exception as e:
            print(f"❌ 数据库连接失败，请检查 MySQL 服务是否开启或密码是否正确。报错信息: {e}")
            return None

    def create_tables(self):
        """根据比赛要求，自动创建核心财务表"""
        if not self.connection:
            return

        # 这里我们先建利润表和资产负债表作为 Baseline，后续可随时扩展
        tables_sql = {
            # 1. 核心业绩指标表
            "core_performance_indicators_sheet": """
                        CREATE TABLE IF NOT EXISTS core_performance_indicators_sheet (
                            stock_code VARCHAR(10) NOT NULL,
                            stock_abbr VARCHAR(50),
                            report_period VARCHAR(20) NOT NULL,
                            eps DECIMAL(24, 4) COMMENT '每股收益',
                            total_operating_revenue DECIMAL(24, 4) COMMENT '营业总收入(万元)',
                            operating_revenue_yoy_growth DECIMAL(24, 4) COMMENT '营业总收入-同比增长(%)',
                            net_profit_10k_yuan DECIMAL(24, 4) COMMENT '净利润(万元)',
                            net_profit_yoy_growth DECIMAL(24, 4) COMMENT '净利润-同比增长(%)',
                            roe DECIMAL(24, 4) COMMENT '净资产收益率(%)',
                            PRIMARY KEY (stock_code, report_period)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """,
            # 2. 利润表
            "income_sheet": """
                        CREATE TABLE IF NOT EXISTS income_sheet (
                            stock_code VARCHAR(10) NOT NULL,
                            stock_abbr VARCHAR(50),
                            report_period VARCHAR(20) NOT NULL,
                            total_operating_revenue DECIMAL(24, 4),
                            operating_revenue DECIMAL(24, 4),
                            operating_expense_total DECIMAL(24, 4),
                            operating_expense DECIMAL(24, 4),
                            business_taxes_and_surcharges DECIMAL(24, 4),
                            sales_expense DECIMAL(24, 4),
                            management_expense DECIMAL(24, 4),
                            rd_expense DECIMAL(24, 4),
                            financial_expense DECIMAL(24, 4),
                            interest_expense DECIMAL(24, 4),
                            interest_income DECIMAL(24, 4),
                            other_income DECIMAL(24, 4),
                            investment_income DECIMAL(24, 4),
                            fair_value_change_income DECIMAL(24, 4),
                            credit_impairment_loss DECIMAL(24, 4),
                            asset_impairment_loss DECIMAL(24, 4),
                            asset_disposal_income DECIMAL(24, 4),
                            operating_profit DECIMAL(24, 4),
                            non_operating_income DECIMAL(24, 4),
                            non_operating_expense DECIMAL(24, 4),
                            total_profit DECIMAL(24, 4),
                            income_tax_expense DECIMAL(24, 4),
                            net_profit DECIMAL(24, 4),
                            PRIMARY KEY (stock_code, report_period)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """,
            # 3. 资产负债表
            "balance_sheet": """
                        CREATE TABLE IF NOT EXISTS balance_sheet (
                            stock_code VARCHAR(10) NOT NULL,
                            stock_abbr VARCHAR(50),
                            report_period VARCHAR(20) NOT NULL,
                            asset_cash_and_cash_equivalents DECIMAL(24, 4),
                            asset_accounts_receivable DECIMAL(24, 4),
                            asset_inventory DECIMAL(24, 4),
                            asset_total_current_assets DECIMAL(24, 4),
                            asset_total_non_current_assets DECIMAL(24, 4),
                            asset_total_assets DECIMAL(24, 4),
                            liability_total_current_liabilities DECIMAL(24, 4),
                            liability_total_non_current_liabilities DECIMAL(24, 4),
                            liability_total_liabilities DECIMAL(24, 4),
                            equity_total_equity DECIMAL(24, 4),
                            PRIMARY KEY (stock_code, report_period)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """,
            # 4. 现金流量表
            "cash_flow_sheet": """
                        CREATE TABLE IF NOT EXISTS cash_flow_sheet (
                            stock_code VARCHAR(10) NOT NULL,
                            stock_abbr VARCHAR(50),
                            report_period VARCHAR(20) NOT NULL,
                            operating_cf_inflow_total DECIMAL(24, 4),
                            operating_cf_outflow_total DECIMAL(24, 4),
                            operating_cf_net_amount DECIMAL(24, 4),
                            investing_cf_inflow_total DECIMAL(24, 4),
                            investing_cf_outflow_total DECIMAL(24, 4),
                            investing_cf_net_amount DECIMAL(24, 4),
                            financing_cf_inflow_total DECIMAL(24, 4),
                            financing_cf_outflow_total DECIMAL(24, 4),
                            financing_cf_net_amount DECIMAL(24, 4),
                            PRIMARY KEY (stock_code, report_period)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """
        }
        try:
            with self.connection.cursor() as cursor:
                for table_name, sql in tables_sql.items():
                    cursor.execute(sql)
                    print(f"   - 结构化表格就绪: {table_name}")
            self.connection.commit()
            print("🎉 所有数据库表结构已初始化完成！数据“粮仓”已建好。")
        except Exception as e:
            print(f"❌ 建表失败: {e}")
            traceback.print_exc()


if __name__ == "__main__":
    # ================= 注意 =================
    # 请把下面的 'YOUR_PASSWORD' 换成你本地 MySQL 的真实密码 (如 '123456')
    db = DatabaseConnector(password='123456')

    if db.connection:
        db.create_tables()
        db.connection.close()