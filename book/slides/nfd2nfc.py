#!/usr/bin/env python3
import os
import unicodedata

for filename in os.listdir('.'):
    nfc_name = unicodedata.normalize('NFC', filename)
    if filename != nfc_name:
        os.rename(filename, nfc_name)
        print(f'{filename} → {nfc_name}')
