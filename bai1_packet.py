"""Chặng 1 - Bài 1: Kiểm tra gói tin cảm biến động cơ ESP32."""


def inspect_motor_packet(packet: dict) -> str:
    temp = packet.get("temp_c")
    volt = packet.get("voltage_v")

    if temp is None or volt is None:
        return "INVALID"

    if temp < -40.0 or temp > 200.0:
        return "INVALID"

    if temp >= 75.0 or volt < 20.0:
        return "CRITICAL"

    if temp >= 60.0:
        return "WARNING"

    return "NORMAL"


if __name__ == "__main__":
    print("Ca 1 (Bình thường):", inspect_motor_packet({"temp_c": 45.0, "voltage_v": 24.0}))
    print("Ca 2 (Thiếu áp)   :", inspect_motor_packet({"temp_c": 45.0}))
    print("Ca 3 (Nhiễu rác)  :", inspect_motor_packet({"temp_c": 999.0, "voltage_v": 24.0}))
    print("Ca 4 (Quá nhiệt)  :", inspect_motor_packet({"temp_c": 80.0, "voltage_v": 24.0}))
    print("Ca 5 (Sụt áp)     :", inspect_motor_packet({"temp_c": 45.0, "voltage_v": 18.5}))
    print("Ca 6 (Cảnh báo)   :", inspect_motor_packet({"temp_c": 65.0, "voltage_v": 24.0}))
