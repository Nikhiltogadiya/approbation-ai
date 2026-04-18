const DOCUMENT_CATEGORIES = [
  { code: "ANTRAG_APPROBATION", label: "Antrag Approbation" },
  { code: "NACHWEIS_ZUSTAENDIGKEIT", label: "Nachweis Zustaendigkeit" },
  { code: "CV_SIGNED", label: "Lebenslauf (signiert)" },
  { code: "DIPLOMA", label: "Ausbildungsnachweis Diploma" },
  { code: "CURRICULUM", label: "Studienplan Curriculum" },
  { code: "ARBEITSZEUGNIS", label: "Arbeitszeugnis" },
  { code: "LICENSE", label: "Berufslizenz Heimatland" },
  { code: "PASSPORT", label: "Identitaetsnachweis Reisepass" },
  { code: "MELDEBESCHEINIGUNG", label: "Aufenthaltsbescheinigung" },
  { code: "BIRTH_CERT", label: "Geburtsurkunde" },
  { code: "NAME_CHANGE", label: "Namensaenderung" },
  { code: "EU_FUEHRUNGSZEUGNIS", label: "Europaeisches Fuehrungszeugnis" },
  { code: "HEIMAT_FUEHRUNGSZEUGNIS", label: "Fuehrungszeugnis Heimatland" },
  { code: "GOOD_STANDING", label: "Certificate of Good Standing" },
  { code: "AERZTLICHE_BESCHEINIGUNG", label: "Aerztliche Bescheinigung" },
  { code: "B2_CERT", label: "Sprachzertifikat B2" },
  { code: "FSP_CERT", label: "Fachsprachpruefung FSP" },
  { code: "PROMOTIONSURKUNDE", label: "Promotionsurkunde" }
];

const CATEGORY_BY_CODE = DOCUMENT_CATEGORIES.reduce((accumulator, category) => {
  accumulator[category.code] = category;
  return accumulator;
}, {});

function getCategoryByCode(code) {
  return CATEGORY_BY_CODE[code] || null;
}

function isValidCategoryCode(code) {
  return Boolean(getCategoryByCode(code));
}

module.exports = {
  DOCUMENT_CATEGORIES,
  getCategoryByCode,
  isValidCategoryCode
};
