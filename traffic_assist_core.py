import cv2
import numpy as np
from ultralytics import YOLO
import pygame

def classify_light_color(crop_img):
    if crop_img.size == 0:
        return "UNKNOWN"

    hsv = cv2.cvtColor(crop_img, cv2.COLOR_BGR2HSV)

    # Red spans both ends of the HSV hue wheel
    lower_red1 = np.array([0, 70, 70])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 70, 70])
    upper_red2 = np.array([180, 255, 255])

    # Green range
    lower_green = np.array([40, 70, 70])
    upper_green = np.array([90, 255, 255])

    mask_r1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask_r2 = cv2.inRange(hsv, lower_red2, upper_red2)
    mask_red = cv2.bitwise_or(mask_r1, mask_r2)
    mask_green = cv2.inRange(hsv, lower_green, upper_green)

    red_count = cv2.countNonZero(mask_red)
    green_count = cv2.countNonZero(mask_green)

    min_pixel_threshold = 20

    if red_count > green_count and red_count > min_pixel_threshold:
        return "RED"
    elif green_count > red_count and green_count > min_pixel_threshold:
        return "GREEN"

    return "UNKNOWN"

def run_pipeline(video_path, model_path="best.pt", sound_path="beep.wav", output_path="classified_output.mp4"):
    # --- AUDIO SETUP (Scoped safely inside the function) ---
    buzzer_sound = None
    try:
        pygame.mixer.init()
        buzzer_sound = pygame.mixer.Sound(sound_path)
        print(f"Audio loaded successfully: {sound_path}")
    except Exception as e:
        print(f"Audio notice: {e}. Running in visual-only mode.")

    # --- MODEL & VIDEO SETUP ---
    model = YOLO(model_path)
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        print(f"Error: Unable to open video source '{video_path}'")
        return

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    # Explicit window setup for desktop environments
    window_name = "Smart Traffic Light Assistant"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1280, 720)

    print(f"Processing video: {video_path} (Press 'q' in window to exit)...")

    previous_state = "UNKNOWN"
    cooldown_frames = 0

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # --- COOLDOWN LOGIC ---
        if cooldown_frames > 0:
            cooldown_frames -= 1
            cv2.putText(frame, "SYSTEM SLEEP (5s COOLDOWN)", (30, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)

            if cooldown_frames == 0:
                previous_state = "UNKNOWN"
                print("--- Waking up: State reset to UNKNOWN ---")

            out.write(frame)
            cv2.imshow(window_name, frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            continue

        # --- DETECTION & CLASSIFICATION ---
        results = model.predict(source=frame, conf=0.35, verbose=False)
        frame_votes = {"RED": 0, "GREEN": 0, "UNKNOWN": 0}

        for box in results[0].boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])

            crop = frame[y1:y2, x1:x2]
            status = classify_light_color(crop)
            frame_votes[status] += 1

            color_bgr = (128, 128, 128)
            if status == "RED":
                color_bgr = (0, 0, 255)
            elif status == "GREEN":
                color_bgr = (0, 255, 0)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color_bgr, 2)
            cv2.putText(frame, f"{status} {conf:.2f}", (x1, max(20, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color_bgr, 2)

        # --- MAJORITY VOTE STATE TRACKING ---
        current_state = "UNKNOWN"
        if frame_votes["GREEN"] > frame_votes["RED"]:
            current_state = "GREEN"
        elif frame_votes["RED"] > frame_votes["GREEN"]:
            current_state = "RED"
        else:
            if previous_state != "UNKNOWN":
                current_state = previous_state

        # --- TRANSITION TRIGGER ---
        if previous_state == "RED" and current_state == "GREEN":
            print(">>> ALERT: LIGHT TURNED GREEN! ACTIVATING COOLDOWN <<<")
            cv2.putText(frame, "!!! ALERT: GO !!!", (int(width/2) - 150, 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 255, 0), 5)

            if buzzer_sound is not None:
                buzzer_sound.play()

            cooldown_frames = int(fps * 5)

        if cooldown_frames == 0:
            cv2.putText(frame, f"System State: {current_state}", (30, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)

        previous_state = current_state

        # Save and render frame
        out.write(frame)
        cv2.imshow(window_name, frame)

        # 1ms delay allows GUI event loop to draw the window
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print(">>> Playback stopped by user. <<<")
            break

    cap.release()
    out.release()
    cv2.destroyAllWindows()
    print(f"Finished! Output saved to: {output_path}")

if __name__ == "__main__":
    run_pipeline("dashcam.mp4")
