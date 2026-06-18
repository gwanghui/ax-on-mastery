// eslint-disable-next-line @typescript-eslint/no-var-requires,no-undef
const fs = require('fs');
// eslint-disable-next-line @typescript-eslint/no-var-requires,no-undef
const path = require('path');

function mergeTranslations() {
  const langs = ['ko', 'en'];
  const localesDir = './src/i18n/locales';

  langs.forEach(lang => {
    const originalPath = path.join(localesDir, lang, 'translation.backup.json');
    const newPath = path.join(localesDir, lang, 'translation.json');

    if (fs.existsSync(originalPath) && fs.existsSync(newPath)) {
      const original = JSON.parse(fs.readFileSync(originalPath, 'utf8'));
      const newTranslations = JSON.parse(fs.readFileSync(newPath, 'utf8'));

      // 기존 번역을 유지하면서 새로운 키만 추가
      const merged = {
        ...original,
        ...Object.fromEntries(
          Object.entries(newTranslations).filter(([key]) => !original[key])
        )
      };

      fs.writeFileSync(newPath, JSON.stringify(merged, null, 2));
      fs.unlinkSync(originalPath); // 백업 파일 삭제
    }
  });
}

// function mergeTranslations() {
//   const langs = ['ko', 'en'];
//   const localesDir = './src/i18n/locales';
//
//   langs.forEach(lang => {
//     const backupPath = path.join(localesDir, lang, 'translation.backup.json');
//     const currentPath = path.join(localesDir, lang, 'translation.json');
//
//     if (fs.existsSync(backupPath) && fs.existsSync(currentPath)) {
//       const backup = JSON.parse(fs.readFileSync(backupPath, 'utf8'));
//       const current = JSON.parse(fs.readFileSync(currentPath, 'utf8'));
//
//       // 백업에서 현재 파일로 누락된 번역 복원
//       const merged = {
//         ...backup,  // 기존 번역 유지
//         ...current  // 새로운 키 추가
//       };
//
//       fs.writeFileSync(currentPath, JSON.stringify(merged, null, 2));
//       fs.unlinkSync(backupPath); // 백업 파일 삭제
//     }
//   });
// }

// eslint-disable-next-line no-undef
module.exports = mergeTranslations;
