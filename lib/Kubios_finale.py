import network
import json
import struct
from time import sleep
from umqtt.simple import MQTTClient


SSID = "R4_24"
PASSWORD = "N1il022!"
BROKER_IP = "192.168.4.253"
PORT = 21883


MAC_ADDRESS = "28CDC105776B"

# User folder name used when saving files to filesystem
# CHANGED: this is now intended to be set from profile selection
USER = None


# wifi connect
def connect_wlan():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)

    while not wlan.isconnected():
        print("Connecting...")
        sleep(1)

    print("Connected. IP:", wlan.ifconfig()[0])


""" mikaelin funktio
def CreateDataFile(date, hr, readiness, age, stress, rmssd, pns, sns, sdnn, user):

    data = bytearray()

    # basic integer values (1 byte each)
    data += struct.pack('B', hr)
    data += struct.pack('B', readiness)
    data += struct.pack('B', age)

    # HRV metrics (stored as 2-byte integers)
    data += struct.pack('>H', int(stress))
    data += struct.pack('>H', int(rmssd))
    data += struct.pack('>H', int(pns))
    data += struct.pack('>H', int(sns))
    data += struct.pack('>H', int(sdnn))

    # write file to user folder
    f = open(f"/users/{user}/{date}", "wb")
    f.write(data)
    f.close()

    print("File saved:", date)
"""

# store data
kubios_data = None


# kubios response handler
def kubios_response(msg):
    """
    Convert MQTT to dictionary
    """

    try:
        response = json.loads(msg.decode())
        analysis = response["data"]["analysis"]

        return {

            "hr": int(analysis["mean_hr_bpm"]),

            "age": int(analysis["physiological_age"]),

            "stress": float(analysis["stress_index"]),

            "readiness": int(analysis["readiness"]),

            "rmssd": float(analysis["rmssd_ms"]),
            "pns": float(analysis["pns_index"]),
            "sns": float(analysis["sns_index"]),
            "sdnn": float(analysis["sdnn_ms"]),

            "timestamp": analysis["create_timestamp"]
        }

    except:
        print("error in kubios response")
        return None


# callback
def mqtt_callback(topic, msg):
    global kubios_data

    topic = topic.decode()

    if topic == "database/response":
        print("--- DATABASE RESPONSE ---", msg)

    elif topic == "kubios/response":
        print("--- KUBIOS RESPONSE ---")

        kubios_data = kubios_response(msg)

        if kubios_data:
            print("Kubios data stored successfully")


def connect_mqtt():
    client = MQTTClient("gagga", server=BROKER_IP, port=PORT)

    client.set_callback(mqtt_callback)

    client.connect()

    client.subscribe("kubios/response")
    client.subscribe("database/response")

    return client


# send kubios request
def send_kubios_request(client, rri_data):
    """
    Sends raw HR interval data to Kubios server
    """

    message = {
        "mac": MAC_ADDRESS,
        "type": "RRI",
        "data": rri_data,
        "analysis": {"type": "readiness"}
    }

    client.publish("kubios/request", json.dumps(message))
    print("Kubios request sent")


# add patient
def patient_add(client, patient_name):
    message = {
        "mac": MAC_ADDRESS,
        "patient_name": patient_name
    }

    client.publish(
        "database/patients/add",
        json.dumps(message)
    )

    print("Sent patient add:", patient_name)


# PATIENT LIST
def send_patient_list(client):
    message = {"mac": MAC_ADDRESS}

    client.publish(
        "database/patients/list",
        json.dumps(message)
    )

    print("Requested patient list")


# add new record
def add_record(client):
    message = {
        "mac": MAC_ADDRESS,
        "timestamp": 123456789,
        "mean_hr": 78,
        "mean_ppi": 789,
        "rmssd": 23,
        "sdnn": 23,
        "sns": 1.234,
        "pns": -1.234,
        "patient_id": 2
    }

    client.publish(
        "database/records/add",
        json.dumps(message)
    )

    print("Record sent")


# save if data from kubios
def save_if_ready():
    global kubios_data

    if not kubios_data:
        return

    CreateDataFile(
        date="testfile",
        hr=kubios_data["hr"],
        readiness=kubios_data["readiness"],
        age=kubios_data["age"],
        stress=kubios_data["stress"],
        rmssd=kubios_data["rmssd"],
        pns=kubios_data["pns"],
        sns=kubios_data["sns"],
        sdnn=kubios_data["sdnn"],
        user=USER if USER is not None else "unknown"
    )

    kubios_data = None


# main
def main():
    connect_wlan()
    client = connect_mqtt()

    # example HR interval data
    rri_data = [828, 836, 852, 760, 800, 796, 856, 824, 808, 776]

    # CHANGED: create patient using selected profile name
    patient_add(client, USER if USER is not None else "unknown")

    send_kubios_request(client, rri_data)

    while True:
        client.check_msg()
        save_if_ready()
        sleep(1)


if __name__ == "__main__":
    main()