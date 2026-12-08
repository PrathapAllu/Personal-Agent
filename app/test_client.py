from app.mcp.mcp_server import get_sales_total, get_order_count


print(get_sales_total(start_date="2024-10-01", end_date="2024-10-31"))
print(get_order_count(start_date="2024-10-01", end_date="2024-10-31"))
