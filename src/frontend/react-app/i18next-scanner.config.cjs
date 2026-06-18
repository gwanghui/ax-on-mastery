// i18next-scanner.config.cjs
/* eslint-env node */

/*
 * "type: modules" in package.json defines ESM module mode.
 * However, i18next-scanner does not support ESM module mode, so we have to use CommonJS module mode here.
 * See for example: https://github.com/manuelbieh/react-ssr-setup/blob/master/i18next-scanner.config.ts
 */

// eslint-disable-next-line @typescript-eslint/no-var-requires
const fs = require('fs');
// eslint-disable-next-line @typescript-eslint/no-var-requires
const path = require('path');
// eslint-disable-next-line @typescript-eslint/no-var-requires
const typescriptTransform = require("i18next-scanner-typescript");

// 백업 함수
function backupTranslationFiles() {
  const langs = ['ko', 'en'];
  const localesDir = './src/i18n/locales';

  langs.forEach(lang => {
    const filePath = path.join(localesDir, lang, 'translation.json');
    if (fs.existsSync(filePath)) {
      const backupPath = path.join(localesDir, lang, `translation.backup.json`);
      fs.copyFileSync(filePath, backupPath);
    }
  });
}

// 기존 번역 파일 로드
function loadExistingTranslations() {
  const langs = ['ko', 'en'];
  const existing = {};

  langs.forEach(lang => {
    const filePath = path.join('./src/i18n/locales', lang, 'translation.json');
    if (fs.existsSync(filePath)) {
      existing[lang] = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    }
  });

  return existing;
}

// 기존 번역과 병합
const existingTranslations = loadExistingTranslations();

module.exports = {
  input: [
    'src/**/*.{js,jsx,ts,tsx}',
    '!src/**/*.spec.{js,jsx,ts,tsx}',
    '!src/i18n/**',
    '!**/node_modules/**',
  ],
  options: {
    debug: true,
    lngs: ['ko', 'en'],
    defaultLng: 'ko',
    ns: ['translation'],
    defaultNs: 'translation',
    func: {
      // 번역 함수 이름 목록
      list: ['i18next.t', 'i18n.t', '$i18n.t', 't'],
      extensions: ['.js', '.jsx']   // .ts, .tsx 입력 X
    },
    trans: {
      component: 'Trans',
      extensions: ['.js', '.jsx']   // .ts, .tsx 입력 X
    },
    resource: {
      // 번역 파일 경로. {{lng}}, {{ns}}는 언어 및 네임스페이스로 대체
      loadPath: path.join(__dirname, "src/i18n/locales/{{lng}}/{{ns}}.json"),
      savePath: path.join(__dirname, "src/i18n/locales/{{lng}}/{{ns}}.json"),
      jsonIndent: 2,
      lineEnding: '\n'
    },
    defaultValue: (lng, _ns, key) => {
      // 기존 번역이 있으면 그것을 사용
      if (existingTranslations[lng]?.[key]) {
        return existingTranslations[lng][key];
      }
      // 없으면 기본 동작
      if (lng === 'ko') return `${key}`;
      return `${key}`;
    },
    nsSeparator: ':',
    keySeparator: '.',
    interpolation: {
      prefix: '{{',
      suffix: '}}'
    }
  },
  // TypeScript 파일 변환 설정
  transform: typescriptTransform({ extensions: [".ts", ".tsx"] }),
};

// 실행 전 백업 생성
backupTranslationFiles();
