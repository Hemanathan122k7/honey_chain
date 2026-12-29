"""Initial schema — all tables, indexes, enums.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-17 00:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------ enums
    op.execute("CREATE TYPE user_role AS ENUM ('BEEKEEPER', 'ADMIN')")
    op.execute("CREATE TYPE hive_status AS ENUM ('NORMAL', 'WARNING', 'CRITICAL')")
    op.execute("CREATE TYPE notification_severity AS ENUM ('INFO', 'WARNING', 'CRITICAL')")
    op.execute("CREATE TYPE notification_status AS ENUM ('ACTIVE', 'ACKNOWLEDGED', 'RESOLVED')")
    op.execute("CREATE TYPE prediction_tier AS ENUM ('PRELIMINARY', 'TRAINED')")

    # ------------------------------------------------------------------ users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.Enum("BEEKEEPER", "ADMIN", name="user_role"), nullable=False, server_default="BEEKEEPER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("notify_email", sa.Boolean(), server_default="true"),
        sa.Column("notify_critical_only", sa.Boolean(), server_default="false"),
        sa.Column("temperature_unit", sa.String(1), server_default="C"),
        sa.Column("weight_unit", sa.String(2), server_default="kg"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"])

    # ------------------------------------------------------------------ hives
    op.create_table(
        "hives",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(512)),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("tare_weight_kg", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("bee_brood_baseline_kg", sa.Float(), nullable=False, server_default="1.5"),
        sa.Column("target_honey_yield_kg", sa.Float(), server_default="10.0"),
        sa.Column("temp_min_alert_c", sa.Float()),
        sa.Column("temp_max_alert_c", sa.Float()),
        sa.Column("humidity_min_alert_pct", sa.Float()),
        sa.Column("humidity_max_alert_pct", sa.Float()),
        sa.Column("weight_drop_alert_pct", sa.Float(), server_default="5.0"),
        sa.Column("weight_drop_window_min", sa.Integer(), server_default="60"),
        sa.Column("sound_alert_multiplier", sa.Float(), server_default="2.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_hives_id", "hives", ["id"])
    op.create_index("ix_hives_owner_id", "hives", ["owner_id"])

    # ------------------------------------------------------------------ iot_devices
    op.create_table(
        "iot_devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="SET NULL")),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.String(64), nullable=False, unique=True),
        sa.Column("api_key_hash", sa.String(255), nullable=False),
        sa.Column("fw_version", sa.String(32)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("calibration_factor", sa.Float()),
        sa.Column("tare_offset_raw", sa.Float()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("last_seq", sa.Integer()),
        sa.Column("total_readings", sa.Integer(), server_default="0"),
        sa.Column("failed_readings", sa.Integer(), server_default="0"),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_iot_devices_id", "iot_devices", ["id"])
    op.create_index("ix_iot_devices_device_id", "iot_devices", ["device_id"])
    op.create_index("ix_iot_devices_hive_id", "iot_devices", ["hive_id"])
    op.create_index("ix_iot_devices_owner_id", "iot_devices", ["owner_id"])
    op.create_index("ix_iot_devices_last_seen_at", "iot_devices", ["last_seen_at"])

    # ------------------------------------------------------------------ sensor_readings
    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.Integer(), sa.ForeignKey("iot_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_device_id", sa.String(64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("temperature_c", sa.Float()),
        sa.Column("humidity_pct", sa.Float()),
        sa.Column("weight_kg", sa.Float()),
        sa.Column("sound_level", sa.Float()),
        sa.Column("wifi_rssi", sa.Float()),
        sa.Column("fw_version", sa.String(32)),
        sa.Column("is_flagged", sa.Boolean(), server_default="false"),
        sa.Column("flag_reason", sa.String(512)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_sensor_readings_id", "sensor_readings", ["id"])
    op.create_index("ix_sensor_readings_ts", "sensor_readings", ["ts"])
    op.create_index("ix_sensor_readings_hive_ts", "sensor_readings", ["hive_id", "ts"])
    op.create_index("ix_sensor_readings_device_ts", "sensor_readings", ["device_id", "ts"])
    # Unique constraint to prevent duplicate (device_id, seq) on same device
    op.create_unique_constraint("uq_sensor_readings_device_seq", "sensor_readings", ["device_id", "seq"])

    # ------------------------------------------------------------------ rollup 1-min
    op.create_table(
        "sensor_rollup_1min",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("bucket", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temp_avg", sa.Float()), sa.Column("temp_min", sa.Float()), sa.Column("temp_max", sa.Float()),
        sa.Column("humidity_avg", sa.Float()), sa.Column("humidity_min", sa.Float()), sa.Column("humidity_max", sa.Float()),
        sa.Column("weight_avg", sa.Float()), sa.Column("weight_min", sa.Float()), sa.Column("weight_max", sa.Float()),
        sa.Column("sound_avg", sa.Float()), sa.Column("sound_max", sa.Float()),
        sa.Column("reading_count", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rollup_1min_hive_bucket", "sensor_rollup_1min", ["hive_id", "bucket"])
    op.create_unique_constraint("uq_rollup_1min_hive_bucket", "sensor_rollup_1min", ["hive_id", "bucket"])

    # ------------------------------------------------------------------ rollup 1-hour
    op.create_table(
        "sensor_rollup_1hour",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("bucket", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temp_avg", sa.Float()), sa.Column("temp_min", sa.Float()), sa.Column("temp_max", sa.Float()),
        sa.Column("humidity_avg", sa.Float()), sa.Column("humidity_min", sa.Float()), sa.Column("humidity_max", sa.Float()),
        sa.Column("weight_avg", sa.Float()), sa.Column("weight_min", sa.Float()), sa.Column("weight_max", sa.Float()),
        sa.Column("sound_avg", sa.Float()), sa.Column("sound_max", sa.Float()),
        sa.Column("reading_count", sa.Integer(), server_default="0"),
        sa.Column("weight_delta_kg", sa.Float()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_rollup_1hour_hive_bucket", "sensor_rollup_1hour", ["hive_id", "bucket"])
    op.create_unique_constraint("uq_rollup_1hour_hive_bucket", "sensor_rollup_1hour", ["hive_id", "bucket"])

    # ------------------------------------------------------------------ hive_monitoring_records
    op.create_table(
        "hive_monitoring_records",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.Enum("NORMAL", "WARNING", "CRITICAL", name="hive_status"), nullable=False),
        sa.Column("temperature_c", sa.Float()),
        sa.Column("humidity_pct", sa.Float()),
        sa.Column("weight_kg", sa.Float()),
        sa.Column("sound_level", sa.Float()),
        sa.Column("net_honey_estimate_kg", sa.Float()),
        sa.Column("explanations", sa.JSON()),
        sa.Column("recommendations", sa.JSON()),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_hive_monitoring_records_id", "hive_monitoring_records", ["id"])
    op.create_index("ix_hive_monitoring_records_hive_id", "hive_monitoring_records", ["hive_id"])
    op.create_index("ix_hive_monitoring_records_recorded_at", "hive_monitoring_records", ["recorded_at"])

    # ------------------------------------------------------------------ yield_predictions
    op.create_table(
        "yield_predictions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tier", sa.Enum("PRELIMINARY", "TRAINED", name="prediction_tier"), nullable=False),
        sa.Column("model_version", sa.String(64)),
        sa.Column("estimated_honey_kg", sa.Float()),
        sa.Column("daily_growth_kg", sa.Float()),
        sa.Column("weekly_growth_kg", sa.Float()),
        sa.Column("predicted_yield_kg", sa.Float()),
        sa.Column("expected_harvest_date", sa.Date()),
        sa.Column("readiness_pct", sa.Float()),
        sa.Column("confidence_score", sa.Float()),
        sa.Column("confidence_reason", sa.Text()),
        sa.Column("mae", sa.Float()),
        sa.Column("rmse", sa.Float()),
        sa.Column("training_set_size", sa.Integer()),
        sa.Column("feature_names", sa.JSON()),
        sa.Column("recommendations", sa.JSON()),
        sa.Column("assumptions", sa.JSON()),
        sa.Column("predicted_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_yield_predictions_id", "yield_predictions", ["id"])
    op.create_index("ix_yield_predictions_hive_id", "yield_predictions", ["hive_id"])

    # ------------------------------------------------------------------ harvest_records
    op.create_table(
        "harvest_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("harvest_date", sa.Date(), nullable=False),
        sa.Column("quantity_kg", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("weight_before_kg", sa.Float()),
        sa.Column("weight_after_kg", sa.Float()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_harvest_records_id", "harvest_records", ["id"])
    op.create_index("ix_harvest_records_hive_id", "harvest_records", ["hive_id"])

    # ------------------------------------------------------------------ notifications
    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("hive_id", sa.Integer(), sa.ForeignKey("hives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", sa.Enum("INFO", "WARNING", "CRITICAL", name="notification_severity"), nullable=False),
        sa.Column("status", sa.Enum("ACTIVE", "ACKNOWLEDGED", "RESOLVED", name="notification_status"),
                  nullable=False, server_default="ACTIVE"),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text()),
        sa.Column("recommended_action", sa.Text()),
        sa.Column("alert_type", sa.String(64)),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_notifications_id", "notifications", ["id"])
    op.create_index("ix_notifications_hive_id", "notifications", ["hive_id"])
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_alert_type", "notifications", ["alert_type"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("harvest_records")
    op.drop_table("yield_predictions")
    op.drop_table("hive_monitoring_records")
    op.drop_table("sensor_rollup_1hour")
    op.drop_table("sensor_rollup_1min")
    op.drop_table("sensor_readings")
    op.drop_table("iot_devices")
    op.drop_table("hives")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS prediction_tier")
    op.execute("DROP TYPE IF EXISTS notification_status")
    op.execute("DROP TYPE IF EXISTS notification_severity")
    op.execute("DROP TYPE IF EXISTS hive_status")
    op.execute("DROP TYPE IF EXISTS user_role")
