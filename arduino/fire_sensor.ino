/*
 * Autofire Sentinel - Arduino Sensor Node
 * Hardware: MQ-2 Smoke Sensor + DHT11/DHT22 Temperature Sensor
 * Communicates with laptop via USB Serial
 */

#include <DHT.h>

#define MQ2_PIN       A0
#define DHT_PIN       2
#define DHT_TYPE      DHT11     // Change to DHT22 if using DHT22
#define POLL_INTERVAL 1000      // ms

DHT dht(DHT_PIN, DHT_TYPE);

// Thresholds (set after calibration)
int   smokeBaseline   = -1;
float smokeThreshPct  = 0.25;   // 25% above baseline
float tempThreshold   = 45.0;   // degrees C

int   calibrationSamples = 30;
bool  calibrated         = false;

void setup() {
  Serial.begin(9600);
  dht.begin();
  delay(2000);
  calibrate();
}

void calibrate() {
  long sum = 0;
  Serial.println("STATUS:CALIBRATING");
  for (int i = 0; i < calibrationSamples; i++) {
    sum += analogRead(MQ2_PIN);
    delay(1000);
  }
  smokeBaseline = sum / calibrationSamples;
  calibrated = true;
  Serial.print("STATUS:CALIBRATED,BASELINE:");
  Serial.println(smokeBaseline);
}

void loop() {
  int   smokeRaw   = analogRead(MQ2_PIN);
  float temperature = dht.readTemperature();

  if (isnan(temperature)) temperature = 0.0;

  int smokeFlag = 0;
  int tempFlag  = 0;

  if (calibrated) {
    float smokeLimit = smokeBaseline * (1.0 + smokeThreshPct);
    if (smokeRaw > smokeLimit) smokeFlag = 1;
  }

  if (temperature >= tempThreshold) tempFlag = 1;

  // Transmit: SMOKE:<val>,TEMP:<val>,SMOKE_FLAG:<0|1>,TEMP_FLAG:<0|1>
  Serial.print("SMOKE:");   Serial.print(smokeRaw);
  Serial.print(",TEMP:");   Serial.print(temperature, 1);
  Serial.print(",SMOKE_FLAG:"); Serial.print(smokeFlag);
  Serial.print(",TEMP_FLAG:");  Serial.println(tempFlag);

  delay(POLL_INTERVAL);
}
