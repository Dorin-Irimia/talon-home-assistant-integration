"""Constants for the TALON Home Assistant integration."""
from __future__ import annotations

DOMAIN = "talon"
MANUFACTURER = "Talon"
DEFAULT_NAME = "TALON"

# Config keys
CONF_API_URL = "api_url"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_ACCESS_TOKEN = "access_token"
CONF_REFRESH_TOKEN = "refresh_token"
CONF_USER_ID = "user_id"
CONF_REFRESH_INTERVAL = "refresh_interval"
CONF_HOUSEHOLD_ID = "household_id"
CONF_MODULES = "modules"

# Modules — pot fi activate/dezactivate individual de user
MODULE_BUDGET = "budget"
MODULE_SHOPPING = "shopping"
MODULE_VEHICLES = "vehicles"
MODULE_DOCUMENTS = "documents"
MODULE_EVENTS = "events"
MODULE_BILLS = "bills"
MODULE_REMINDERS = "reminders"

DEFAULT_MODULES = {
    MODULE_BUDGET: True,
    MODULE_SHOPPING: True,
    MODULE_VEHICLES: True,
    MODULE_DOCUMENTS: True,
    MODULE_EVENTS: True,
    MODULE_BILLS: True,
    MODULE_REMINDERS: True,
}

DEFAULT_API_URL = "http://localhost:3002"
DEFAULT_REFRESH_INTERVAL = 60  # secunde
MIN_REFRESH_INTERVAL = 15

CURRENCY_RON = "RON"

# Platforms (entități) pe care le populează integrarea
PLATFORMS = ["sensor", "binary_sensor", "button", "number", "select"]

# Storage keys pentru token-uri (sub config_entry)
STORAGE_VERSION = 1
STORAGE_KEY_TOKENS = "tokens"

# Service names
SERVICE_ADD_SHOPPING_ITEM = "add_shopping_item"
SERVICE_UPDATE_SHOPPING_ITEM = "update_shopping_item"
SERVICE_REMOVE_SHOPPING_ITEM = "remove_shopping_item"
SERVICE_MARK_ITEM_BOUGHT = "mark_item_bought"
SERVICE_CLEAR_SHOPPING_LIST = "clear_shopping_list"
SERVICE_SYNC_SHOPPING_LIST = "sync_shopping_list"

SERVICE_ADD_EXPENSE = "add_expense"
SERVICE_ADD_INCOME = "add_income"
SERVICE_UPDATE_TRANSACTION = "update_transaction"
SERVICE_DELETE_TRANSACTION = "delete_transaction"

SERVICE_ADD_EVENT = "add_event"
SERVICE_UPDATE_EVENT = "update_event"
SERVICE_DELETE_EVENT = "delete_event"
SERVICE_MARK_EVENT_DONE = "mark_event_done"

SERVICE_ADD_VEHICLE = "add_vehicle"
SERVICE_UPDATE_VEHICLE = "update_vehicle"
SERVICE_DELETE_VEHICLE = "delete_vehicle"
SERVICE_SET_VEHICLE_AVAILABLE = "set_vehicle_available"
SERVICE_SET_VEHICLE_UNAVAILABLE = "set_vehicle_unavailable"
SERVICE_ADD_VEHICLE_EXPENSE = "add_vehicle_expense"
SERVICE_UPDATE_VEHICLE_MILEAGE = "update_vehicle_mileage"

SERVICE_PAY_BILL = "pay_bill"
SERVICE_REFRESH = "refresh"

# Atribute / câmpuri
ATTR_NAME = "name"
ATTR_QUANTITY = "quantity"
ATTR_ESTIMATED_PRICE = "estimated_price"
ATTR_ACTUAL_PRICE = "actual_price"
ATTR_CATEGORY = "category"
ATTR_STORE = "store"
ATTR_NOTES = "notes"
ATTR_AMOUNT = "amount"
ATTR_DESCRIPTION = "description"
ATTR_DATE = "date"
ATTR_VEHICLE_ID = "vehicle_id"
ATTR_HOUSEHOLD_ID = "household_id"
ATTR_ITEM_ID = "item_id"
ATTR_EVENT_ID = "event_id"
ATTR_TRANSACTION_ID = "transaction_id"
ATTR_PAYMENT_METHOD = "payment_method"
ATTR_FROM_INCOME_ID = "from_income_id"
ATTR_MILEAGE = "mileage"
ATTR_TITLE = "title"
ATTR_START_DATE = "start_date"
ATTR_START_TIME = "start_time"
ATTR_LOCATION = "location"
ATTR_LEAD_MINUTES = "lead_minutes"
