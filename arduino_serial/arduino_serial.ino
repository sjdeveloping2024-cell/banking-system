#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define SS_PIN 10
#define RST_PIN 9

MFRC522 mfrc522(SS_PIN, RST_PIN);
LiquidCrystal_I2C lcd(0x27, 16, 2);

String incomingData = "";

void setup() {
  Serial.begin(9600);
  SPI.begin();
  mfrc522.PCD_Init();
  lcd.init();
  lcd.backlight();

  lcd.setCursor(0,0);
  lcd.print("Waiting...");
}

void loop() {

  if (Serial.available()) {
    incomingData = Serial.readStringUntil('\n');

    if (incomingData.startsWith("TOTAL:")) {
      String total = incomingData.substring(6);
      lcd.clear();
      lcd.setCursor(0,0);
      lcd.print("Total: P");
      lcd.print(total);
      lcd.setCursor(0,1);
      lcd.print("Tap to Pay");
    }

    if (incomingData.startsWith("SUCCESS:")) {
      String balance = incomingData.substring(8);
      lcd.clear();
      lcd.setCursor(0,0);
      lcd.print("Payment OK");
      lcd.setCursor(0,1);
      lcd.print("Bal: P");
      lcd.print(balance);
      delay(3000);
      lcd.clear();
    }

    if (incomingData.startsWith("FAILED")) {
      lcd.clear();
      lcd.setCursor(0,0);
      lcd.print("Payment Failed");
      delay(3000);
      lcd.clear();
    }
  }

  if (!mfrc522.PICC_IsNewCardPresent()) return;
  if (!mfrc522.PICC_ReadCardSerial()) return;

  String uid = "";
  for (byte i = 0; i < mfrc522.uid.size; i++) {
    uid += String(mfrc522.uid.uidByte[i], HEX);
  }

  Serial.println("UID:" + uid);
  delay(1000);
}