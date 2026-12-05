from django.urls import path
from .views import month_table, basetable, doctor_basetable
from .views import doctortable_base, doctortable_month
from .views import sum_days_base, sum_days_month, sum_doctors_base, sum_doctors_month
from .views import update, update_holiday, unlock_month
from .views import shifts_balance
from .views import print_table, report

app_name = "shifts"

urlpatterns = [
    path("monthtable/<str:center_abbr>/<int:month_num>/<int:year>/", month_table, name="month_table"),
    path("basetable/<str:center_abbr>/", basetable, name="basetable"),
    path("basetable/<str:center_abbr>/<str:crm>/", doctor_basetable, name="doctor_basetable"),
    path("doctortable/<str:crm>/", doctortable_base, name="doctortable_base"),
    path("doctortable/<str:crm>/<int:month_num>/<int:year>/", doctortable_month, name="doctortable_month"),

    path("sum-days/<str:center_abbr>/", sum_days_base, name="sum_days_base"),
    path("sum-days/<str:center_abbr>/<int:month_num>/<int:year>/", sum_days_month, name="sum_days_month"),
    
    path("sum-doctors/", sum_doctors_base, name="sum_doctors_base"),
    path("sum-doctors/<int:month_num>/<int:year>/", sum_doctors_month, name="sum_doctors_month"),

    path("balance", shifts_balance, name="shifts_balance"),

    path("update", update, name="update"),
    path("update-holiday", update_holiday, name="update_holiday"),
    path("unlock_month/", unlock_month, name="unlock_month"),

    path("printable/<str:center_abbr>/<int:month_num>/<int:year>/", print_table, name="print_table"),
    path("report/", report, name="report_base"),
    path("report/<int:month_num>/<int:year>/", report, name="report_month"),
    ]