# Microsoft Presidio 및 GLiNER 기반 PII 검출기

---

## 1. Features

1. 현재 머신러닝 모델 설치가 필요한 Presidio NLM 엔진, 그리고 GLiNER 사용은 비활성화 되어 있습니다.
2. 아래 2번에서 볼 수 있듯 영어와 한국어에 대해 다음과 같은 사전 정의된 인식기를 사용할 수 있습니다.
    - CreditCardRecognizer: 영어
    - UsBankRecognizer: 영어
    - UsLicenseRecognizer: 영어
    - UsItinRecognizer: 영어
    - UsPassportRecognizer: 영어
    - UsSsnRecognizer: 영어
    - NhsRecognizer: 영어
    - UkNinoRecognizer: 영어 (비활성화)
    - NhsRecognizer: 영어 (비활성화)
    - SgFinRecognizer: 영어 (비활성화)
    - AuAbnRecognizer: 영어 (비활성화)
    - AuAcnRecognizer: 영어 (비활성화)
    - AuTfnRecognizer: 영어 (비활성화)
    - AuMedicareRecognizer: 영어 (비활성화)
    - InPanRecognizer: 영어 (비활성화)
    - InAadhaarRecognizer: 영어 (비활성화)
    - InVehicleRegistrationRecognizer: 영어 (비활성화)
    - InPassportRecognizer: 영어 (비활성화)
    - CryptoRecognizer: 영어
    - DateRecognizer: 영어
    - EmailRecognizer: 영어
    - IbanRecognizer: 영어
    - IpRecognizer: 영어
    - MedicalLicenseRecognizer: 영어
    - PhoneRecognizer: 영어
    - UrlRecognizer: 영어
    - InVoterRecognizer: 영어 (비활성화)

---

## 2. Predefined Recognizers
```json
[
  {
    "name": "CreditCardRecognizer",
    "supported_languages": [
      {
        "context": [
          "credit", "card", "visa", "mastercard", "cc", "amex",
          "discover", "jcb", "diners", "maestro", "instapayment"
        ],
        "language": "en"
      },
      {
        "context": [
          "tarjeta", "credito", "visa", "mastercard", "cc", "amex",
          "discover", "jcb", "diners", "maestro", "instapayment"
        ],
        "language": "es"
      },
      {
        "language": "it"
      },
      {
        "language": "pl"
      }
    ],
    "type": "predefined"
  },
  {
    "name": "UsBankRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "UsLicenseRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "UsItinRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "UsPassportRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "UsSsnRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "NhsRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "UkNinoRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "SgFinRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "AuAbnRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "AuAcnRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "AuTfnRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "AuMedicareRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "InPanRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "InAadhaarRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "InVehicleRegistrationRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "InPassportRecognizer",
    "supported_languages": ["en"],
    "type": "predefined"
  },
  {
    "name": "EsNifRecognizer",
    "supported_languages": ["es"],
    "type": "predefined"
  },
  {
    "name": "EsNieRecognizer",
    "supported_languages": ["es"],
    "type": "predefined"
  },
  {
    "name": "ItDriverLicenseRecognizer",
    "supported_languages": ["it"],
    "type": "predefined"
  },
  {
    "name": "ItFiscalCodeRecognizer",
    "supported_languages": ["it"],
    "type": "predefined"
  },
  {
    "name": "ItVatCodeRecognizer",
    "supported_languages": ["it"],
    "type": "predefined"
  },
  {
    "name": "ItIdentityCardRecognizer",
    "supported_languages": ["it"],
    "type": "predefined"
  },
  {
    "name": "ItPassportRecognizer",
    "supported_languages": ["it"],
    "type": "predefined"
  },
  {
    "name": "PlPeselRecognizer",
    "supported_languages": ["pl"],
    "type": "predefined"
  },
  {
    "name": "CryptoRecognizer",
    "type": "predefined"
  },
  {
    "name": "DateRecognizer",
    "type": "predefined"
  },
  {
    "name": "EmailRecognizer",
    "type": "predefined"
  },
  {
    "name": "IbanRecognizer",
    "type": "predefined"
  },
  {
    "name": "IpRecognizer",
    "type": "predefined"
  },
  {
    "name": "MedicalLicenseRecognizer",
    "type": "predefined"
  },
  {
    "name": "PhoneRecognizer",
    "type": "predefined"
  },
  {
    "name": "UrlRecognizer",
    "type": "predefined"
  },
  {
    "enabled": false,
    "name": "InVoterRecognizer",
    "type": "predefined"
  }
]
```
