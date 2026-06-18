import i18n from 'i18next';
import LanguageDetector from "i18next-browser-languagedetector";
import { initReactI18next } from "react-i18next";
import translation_ko from "./locales/ko/translation.json";
import translation_en from "./locales/en/translation.json";

const resources = {
  ko: {
    translation: translation_ko,
  },
  en: {
    translation: translation_en,
  },
};

export function initializeI18n() {
  i18n
    .use(initReactI18next)
    .use(LanguageDetector)
    .init({
      resources,
      lng: localStorage.getItem('preferredLanguage') || 'ko', // Default language.
      fallbackLng: "en", // Fallback language.
      debug: true,
      interpolation: {
        escapeValue: false, // react already safes from xss => https://www.i18next.com/translation-function/interpolation#unescape
      },
      react: {
        bindI18n: 'loaded languageChanged',
        bindI18nStore: 'added',
        useSuspense: true,
      },
    });

  return i18n;
}
