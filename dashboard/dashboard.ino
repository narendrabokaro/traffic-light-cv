// Dashboard for Traffic light Assistance designed using Arduino Nano and it will interact with main system using serial communication from Nano to Orange Pi 5 Pro.
// --- PIN DEFINITIONS ---
const int BTN_PIN = 2;
const int BUZZER_PIN = 3;
const int BLUE_LED = 4;
const int YELLOW_LED = 5;
const int RED_LED = 6;
const int GREEN_LED = 7;

// --- STATE MACHINE ENUM ---
enum State { STANDBY, SEARCHING, LOCKED, GREEN_GO, SHUTDOWN };
State currentState = STANDBY;

// --- TIMING VARIABLES ---
unsigned long currentMillis = 0;
unsigned long previousBlinkMillis = 0;
unsigned long greenTransitionStart = 0;
unsigned long buzzerStopTime = 0;

// --- BUTTON TRACKING ---
bool lastBtnState = HIGH; 
unsigned long btnPressTime = 0;
bool btnHandled = false;

// --- TIMING INTERVALS ---
const int YELLOW_BLINK_INTERVAL = 250; // 2 Hz (toggle every 250ms)
const int GREEN_BLINK_INTERVAL = 125;  // 4 Hz (toggle every 125ms)
const int GREEN_ALERT_DURATION = 1500; // 1.5 second alert

void setup() {
  Serial.begin(115200);
  
  // Use internal pull-up for the button (pressed = LOW)
  pinMode(BTN_PIN, INPUT_PULLUP);
  
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(BLUE_LED, OUTPUT);
  pinMode(YELLOW_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);

  // Initialize in Standby
  setAllOff();
  digitalWrite(BLUE_LED, HIGH);
}

void loop() {
  currentMillis = millis();

  // If in shutdown, do nothing except finishing the 1s beep
  if (currentState == SHUTDOWN) {
    if (currentMillis < buzzerStopTime) {
      digitalWrite(BUZZER_PIN, HIGH);
    } else {
      digitalWrite(BUZZER_PIN, LOW);
    }
    return; // Halt all other processing (ignore button and serial)
  }

  handleSerial();
  handleButton();
  updateStates();
}

void handleSerial() {
  if (Serial.available() > 0) {
    char cmd = Serial.read();
    
    if (cmd == 'S') {
      currentState = STANDBY;
      setAllOff();
      digitalWrite(BLUE_LED, HIGH);
    } 
    else if (cmd == 'F') {
      currentState = SEARCHING;
      setAllOff();
    } 
    else if (cmd == 'L') {
      currentState = LOCKED;
      setAllOff();
      digitalWrite(RED_LED, HIGH);
    } 
    else if (cmd == 'G') {
      currentState = GREEN_GO;
      setAllOff();
      greenTransitionStart = currentMillis;
    }
  }
}

void handleButton() {
  bool reading = digitalRead(BTN_PIN);
  
  // 1. Button just pressed
  if (reading == LOW && lastBtnState == HIGH) {
    btnPressTime = currentMillis;
    
    // Instantaneous 30ms UI micro-chirp
    digitalWrite(BUZZER_PIN, HIGH); 
    buzzerStopTime = currentMillis + 30; 
    
    btnHandled = false;
    delay(20); // Quick 20ms hardware debounce
  }
  
  // 2. Button is being held down
  if (reading == LOW && lastBtnState == LOW && !btnHandled) {
    // Trigger shutdown if held for >= 3 seconds
    if (currentMillis - btnPressTime >= 3000) {
      Serial.print('X');
      currentState = SHUTDOWN;
      setAllOff(); // Immediately kill all LEDs
      buzzerStopTime = currentMillis + 1000; // Set 1-second beep
      btnHandled = true;
    }
  }
  
  // 3. Button just released
  if (reading == HIGH && lastBtnState == LOW) {
    // Trigger wake if released under 1 second
    if (!btnHandled && (currentMillis - btnPressTime <= 1000)) {
      Serial.print('W');
    }
    btnHandled = true;
    delay(20); // Quick 20ms hardware debounce
  }
  
  lastBtnState = reading;
}

void updateStates() {
  // Independent override for the buzzer stop time (handles UI chirp and shutdown beep)
  if (currentMillis < buzzerStopTime) {
    digitalWrite(BUZZER_PIN, HIGH);
  } else if (currentState != GREEN_GO) {
    digitalWrite(BUZZER_PIN, LOW); 
  }

  // Handle active flashing states
  if (currentState == SEARCHING) {
    if (currentMillis - previousBlinkMillis >= YELLOW_BLINK_INTERVAL) {
      previousBlinkMillis = currentMillis;
      digitalWrite(YELLOW_LED, !digitalRead(YELLOW_LED));
    }
  } 
  else if (currentState == GREEN_GO) {
    digitalWrite(BUZZER_PIN, HIGH); // Solid tone during the alert
    
    // Check if the 1.5s duration has expired
    if (currentMillis - greenTransitionStart >= GREEN_ALERT_DURATION) {
      currentState = STANDBY; // Auto-return
      setAllOff();
      digitalWrite(BLUE_LED, HIGH);
    } else {
      // 4 Hz flash logic
      if (currentMillis - previousBlinkMillis >= GREEN_BLINK_INTERVAL) {
        previousBlinkMillis = currentMillis;
        digitalWrite(GREEN_LED, !digitalRead(GREEN_LED));
      }
    }
  }
}

void setAllOff() {
  digitalWrite(BLUE_LED, LOW);
  digitalWrite(YELLOW_LED, LOW);
  digitalWrite(RED_LED, LOW);
  digitalWrite(GREEN_LED, LOW);
  digitalWrite(BUZZER_PIN, LOW);
}
