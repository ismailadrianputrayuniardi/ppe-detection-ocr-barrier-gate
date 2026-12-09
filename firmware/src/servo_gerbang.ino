#include <Servo.h>

Servo gateServo;
int servoPin = 10;
int posisiTutup = 0;
int posisiBuka = 90;

void setup() {
  // Inisialisasi komunikasi Serial (Baud Rate wajib 9600)
  Serial.begin(9600);

  gateServo.attach(servoPin);
  gateServo.write(posisiTutup);
}

void loop() {
  // Membaca instruksi dari komputer
  if (Serial.available() > 0) {
    char perintah = Serial.read();

    // Eksekusi jika menerima sinyal '1'
    if (perintah == '1') {
      gateServo.write(posisiBuka);  // Buka palang
      delay(5000);                  // Tahan 5 detik
      gateServo.write(posisiTutup); // Tutup kembali
    }
  }
}
