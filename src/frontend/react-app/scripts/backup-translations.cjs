// eslint-disable-next-line @typescript-eslint/no-var-requires,no-undef
const fs = require('fs');
// eslint-disable-next-line @typescript-eslint/no-var-requires,no-undef
const path = require('path');

function backupTranslations() {
  const langs = ['ko', 'en'];
  const localesDir = './src/i18n/locales';

  langs.forEach(lang => {
    const filePath = path.join(localesDir, lang, 'translation.json');
    if (fs.existsSync(filePath)) {
      const backupPath = path.join(localesDir, lang, 'translation.backup.json');
      fs.copyFileSync(filePath, backupPath);
    }
  });
}

// eslint-disable-next-line no-undef
module.exports = backupTranslations;
