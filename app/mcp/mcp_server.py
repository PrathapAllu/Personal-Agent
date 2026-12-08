import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from fastmcp import FastMCP
from app.sales import sales_total, order_count

mcp = FastMCP()

@mcp.tool
def get_sales_total(start_date=None, end_date=None):
    return sales_total(start_date=start_date, end_date=end_date)

@mcp.tool
def get_order_count(status=None, start_date=None, end_date=None):
    return order_count(status=status, start_date=start_date, end_date=end_date)



if __name__ == "__main__":
    mcp.run()