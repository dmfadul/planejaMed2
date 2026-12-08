from django.utils import timezone
from datetime import datetime

ROUTINE_RATE = 142
OVERTIME_RATE = 142

STR_DAY = 26
END_DAY = 25

MORNING_START, MORNING_END = 7, 13
AFTERNOON_START, AFTERNOON_END = 13, 19
CINDERELLA_START, CINDERELLA_END = 19, 1
VAMPIRE_START, VAMPIRE_END = 1, 7

HOUR_RANGE = [x for x in range(MORNING_START, 24)] + [x for x in range(0, VAMPIRE_END + 1)]

SHIFT_CODES = ['dn', 'd', 'm', 't', 'n', 'c', 'v']
SHIFTS_MAP = {
    'dn': (MORNING_START, VAMPIRE_END),
    'dc': (MORNING_START, CINDERELLA_END),
    'd': (MORNING_START, AFTERNOON_END),
    'n': (CINDERELLA_START, VAMPIRE_END),
    'm': (MORNING_START, MORNING_END),
    't': (AFTERNOON_START, AFTERNOON_END),
    'c': (CINDERELLA_START, CINDERELLA_END),
    'v': (VAMPIRE_START, VAMPIRE_END),
    'tn': (AFTERNOON_START, VAMPIRE_END),
    'tc': (AFTERNOON_START, CINDERELLA_END),
    }

DIAS_SEMANA = ["SEGUNDA", "TERÇA", "QUARTA", "QUINTA", "SEXTA", "SABADO", "DOMINGO"]

LEADER = {'name': "DR. VICTOR HUGO MARCASSA", 'crm': 5078}

FIRST_MONTH, FIRST_YEAR = 1, 2025

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]

VACATION_RULES = {
    'new_policy_start_date': timezone.make_aware(
    datetime(year=2023, month=12, day=8),
    timezone.get_current_timezone()
    ),
    'duration_days': 15,
    'minimum_months_worked': 6,
    'new_policy_hours': {'normal': 104, 'overtime': 36},
    'old_policy_hours': {'normal': 52, 'overtime': 36},
    'min_days_per_request': 7,
    'max_split': 2,
    'sick_leave_to_vacation': 3,
}

BONUS_RULES = {
    'bonus_hours': 48,
    'bonus_perc': 0.3,
}

MINIMUM_HOURS_TO_SHOW_BALANCE = -6

# How many months ahead of the current one can be created (locked). None = no limit.
MAX_MONTHS_AHEAD = 3


NUMBER_OF_ROWS_PER_CENTER = {
    "m": {
        "CCG": 9,
        "SADT": 1,
        "CCO": 2,
        "CCQ": 3,
        "ECO": 1,
    },
    "t": {
        "CCG": 9,
        "SADT": 1,
        "CCO": 2,
        "CCQ": 3,
        "ECO": 1,
    },
    "n": {
        "CCG": 6,
        "SADT": 0,
        "CCO": 1,
        "CCQ": 0,
        "ECO": 0,
    },
}