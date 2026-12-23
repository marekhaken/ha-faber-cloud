"""Constants for Faber Cloud."""

from datetime import timedelta

DOMAIN = "faber_cloud"
CONF_REFRESH_TOKEN = "refresh_token"
SCAN_INTERVAL = timedelta(seconds=30)
COMMAND_SETTLE_SECONDS = 3

MODE_NORMAL = "normal"
MODE_STANDBY = "standby"
MODE_AUTO = "aqs_auto"
MODE_24H = "24h"
MODE_DELAY = "delay"
MODE_INTENSIVE_1 = "intensive1"
MODE_INTENSIVE_2 = "intensive2"
