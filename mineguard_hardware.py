
import serial
import time
import re
import csv
import os
import winsound
import threading
from datetime import datetime

# ==========================================
# MINEGUARD AI - PYTHON HARDWARE MONITOR
# ==========================================

SERIAL_PORT = "COM5"
BAUD_RATE = 9600

CSV_FILE = "mineguard_sensor_data.csv"

# Alert settings
WARNING_BEEP = 2000
DANGER_BEEP = 3000

# Shared alert state
current_status = "SENSOR ERROR"
stop_alert = threading.Event()


# ==========================================
# SOUND ALERT SYSTEM
# ==========================================

def sound_alert():

    while not stop_alert.is_set():

        status = current_status

        if status == "WARNING":
            winsound.Beep(WARNING_BEEP, 200)

        elif status == "DANGER":
            winsound.Beep(DANGER_BEEP, 100)

        else:
            stop_alert.wait(0.1)
            continue

        # Pause between beeps
        if status == "WARNING":
            stop_alert.wait(0.3)

        elif status == "DANGER":
            stop_alert.wait(0.1)


# ==========================================
# CSV LOGGER
# ==========================================

def initialize_csv():

    if not os.path.exists(CSV_FILE):

        with open(CSV_FILE, "w", newline="") as file:

            writer = csv.writer(file)

            writer.writerow([
                "Timestamp",
                "Distance_cm",
                "Status"
            ])


def save_data(distance, status):

    with open(CSV_FILE, "a", newline="") as file:

        writer = csv.writer(file)

        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            distance,
            status
        ])


# ==========================================
# SERIAL DATA PARSER
# ==========================================

def parse_sensor_data(line):

    if "SENSOR ERROR" in line:
        return None, "SENSOR ERROR"

    match = re.search(
        r"Obstacle Distance:\s*([\d.]+)\s*cm\s*\|\s*Status:\s*(CLEAR|CAUTION|WARNING|DANGER)",
        line
    )

    if match:

        distance = float(match.group(1))
        status = match.group(2)

        return distance, status

    return None, None


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    global current_status

    initialize_csv()

    print("\n====================================")
    print("       MINEGUARD AI SYSTEM")
    print("       PYTHON HARDWARE MONITOR")
    print("====================================")

    try:

        arduino = serial.Serial(
            SERIAL_PORT,
            BAUD_RATE,
            timeout=1
        )

        time.sleep(2)

        print(f"\nConnected to Arduino on {SERIAL_PORT}")
        print("Monitoring ultrasonic sensor...\n")

        alert_thread = threading.Thread(
            target=sound_alert,
            daemon=True
        )

        alert_thread.start()

        while True:

            raw_data = arduino.readline().decode(
                "utf-8",
                errors="ignore"
            ).strip()

            if not raw_data:
                continue

            distance, status = parse_sensor_data(raw_data)

            if status is None:
                print("Arduino:", raw_data)
                continue

            current_status = status

            timestamp = datetime.now().strftime("%H:%M:%S")

            if distance is not None:

                save_data(distance, status)

                print(
                    f"[{timestamp}] "
                    f"Distance: {distance:7.2f} cm | "
                    f"Status: {status}"
                )

            else:

                print(
                    f"[{timestamp}] "
                    f"Status: SENSOR ERROR"
                )

    except serial.SerialException as error:

        current_status = "SENSOR ERROR"

        print("\nSerial connection error:", error)
        print("Check COM5 and close Arduino Serial Monitor.")

    except KeyboardInterrupt:

        print("\nMineGuard AI monitoring stopped.")

    finally:

        current_status = "SENSOR ERROR"
        stop_alert.set()

        try:
            arduino.close()
        except (NameError, AttributeError):
            pass

        print("Hardware monitoring disconnected.")


if __name__ == "__main__":
    main()
