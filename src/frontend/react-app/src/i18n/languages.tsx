interface LanguageMap {
  [key: string]: {
    text: string;
    description: string;
  };
}

// Language mappings.
export const LANGUAGES = (): LanguageMap => {
  return {
    ko: {
      text: "한국어",
      description: "Korean"
    },
    en: {
      text: "English",
      description: "English"
    }
  };
}
