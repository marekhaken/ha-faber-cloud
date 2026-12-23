"""Constants for Faber Cloud."""

from datetime import timedelta

DOMAIN = "faber_cloud"
CONF_REFRESH_TOKEN = "refresh_token"
SCAN_INTERVAL = timedelta(seconds=30)
COMMAND_SETTLE_SECONDS = 3
# The stored refresh token expires if it is not used for a while.
LOGIN_RENEW_SECONDS = 12 * 3600
LOGIN_RETRY_SECONDS = 10 * 60

MODE_NORMAL = "normal"
MODE_STANDBY = "standby"
MODE_AUTO = "aqs_auto"
MODE_24H = "24h"
MODE_DELAY = "delay"
MODE_INTENSIVE_1 = "intensive1"
MODE_INTENSIVE_2 = "intensive2"
