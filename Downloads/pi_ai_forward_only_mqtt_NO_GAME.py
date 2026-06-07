from picamera2 import Picamera2
import cv2
import time
import json
import paho.mqtt.client as mqtt

# ================= MQTT =================
# MQTT broker runs on this Raspberry Pi
MQTT_BROKER = "127.0.0.1"
MQTT_PORT = 1883

TOPIC_ROBOT_CMD = "luna/robot/cmd"
TOPIC_ROBOT_STATUS = "luna/robot/status"
TOPIC_ROBOT_SENSORS = "luna/robot/sensors"

# ================= FACE DETECTION =================
face = cv2.CascadeClassifier(
    "/usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml"
)

cam = Picamera2()
cam.configure(cam.create_preview_configuration(main={"size": (320, 240)}))
cam.start()
time.sleep(2)

last_cmd = ""
last_status = {}
last_sensors = {}

# ================= MQTT CALLBACKS =================
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("MQTT connected")
        client.subscribe(TOPIC_ROBOT_STATUS)
        client.subscribe(TOPIC_ROBOT_SENSORS)

        # Put robot into face follow mode
        client.publish(TOPIC_ROBOT_CMD, "MODE:1")
        client.publish(TOPIC_ROBOT_CMD, "STOP")
    else:
        print("MQTT connect failed:", rc)

def on_message(client, userdata, msg):
    global last_status, last_sensors

    payload = msg.payload.decode(errors="ignore")

    try:
        data = json.loads(payload)
    except:
        data = payload

    if msg.topic == TOPIC_ROBOT_STATUS:
        last_status = data
        print("STATUS:", data)

    elif msg.topic == TOPIC_ROBOT_SENSORS:
        last_sensors = data

# ================= MQTT START =================
client = mqtt.Client(client_id="luna-pi-face")
client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

# ================= ROBOT COMMAND =================
def send_face_cmd(cmd):
    global last_cmd

    if cmd != last_cmd:
        client.publish(TOPIC_ROBOT_CMD, cmd)
        print("Face cmd:", cmd)
        last_cmd = cmd

def detect_face(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    faces = face.detectMultiScale(gray, 1.1, 5)

    if len(faces) == 0:
        return "STOP"

    # Any face detected = tell ESP32 to stop rotating and move forward
    return "FORWARD"

print("Pi AI started with MQTT")
print("Face detected  -> MQTT luna/robot/cmd = FORWARD")
print("No face        -> MQTT luna/robot/cmd = STOP")

try:
    while True:
        frame = cam.capture_array()

        cmd = detect_face(frame)
        send_face_cmd(cmd)

        time.sleep(0.2)

except KeyboardInterrupt:
    print("\nStopping...")
    client.publish(TOPIC_ROBOT_CMD, "STOP")
    time.sleep(0.2)
    client.loop_stop()
    client.disconnect()
    cam.stop()
    print("Stopped")
