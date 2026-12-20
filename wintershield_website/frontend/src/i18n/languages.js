// English (default) + all 22 languages in the Eighth Schedule of the Indian Constitution
export const SUPPORTED_LANGUAGES = [
  { code: 'en', name: 'English', nativeName: 'English', dir: 'ltr', status: 'complete' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', dir: 'ltr', status: 'core' },
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', dir: 'ltr', status: 'core' },
  { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்', dir: 'ltr', status: 'core' },
  { code: 'bn', name: 'Bengali', nativeName: 'বাংলা', dir: 'ltr', status: 'core' },
  { code: 'mr', name: 'Marathi', nativeName: 'मराठी', dir: 'ltr', status: 'core' },
  { code: 'gu', name: 'Gujarati', nativeName: 'ગુજરાતી', dir: 'ltr', status: 'core' },
  { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ', dir: 'ltr', status: 'core' },
  { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം', dir: 'ltr', status: 'core' },
  { code: 'pa', name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', dir: 'ltr', status: 'core' },
  { code: 'or', name: 'Odia', nativeName: 'ଓଡ଼ିଆ', dir: 'ltr', status: 'core' },
  { code: 'as', name: 'Assamese', nativeName: 'অসমীয়া', dir: 'ltr', status: 'core' },
  { code: 'ur', name: 'Urdu', nativeName: 'اردو', dir: 'rtl', status: 'core' },
  { code: 'ks', name: 'Kashmiri', nativeName: 'کٲشُر', dir: 'rtl', status: 'core' },
  { code: 'sd', name: 'Sindhi', nativeName: 'سنڌي', dir: 'rtl', status: 'core' },
  { code: 'sa', name: 'Sanskrit', nativeName: 'संस्कृतम्', dir: 'ltr', status: 'core' },
  { code: 'ne', name: 'Nepali', nativeName: 'नेपाली', dir: 'ltr', status: 'core' },
  { code: 'kok', name: 'Konkani', nativeName: 'कोंकणी', dir: 'ltr', status: 'core' },
  { code: 'mai', name: 'Maithili', nativeName: 'मैथिली', dir: 'ltr', status: 'core' },
  { code: 'doi', name: 'Dogri', nativeName: 'डोगरी', dir: 'ltr', status: 'core' },
  { code: 'brx', name: 'Bodo', nativeName: 'बड़ो', dir: 'ltr', status: 'core' },
  { code: 'mni', name: 'Manipuri (Meitei)', nativeName: 'মৈতৈলোন্', dir: 'ltr', status: 'core' },
  { code: 'sat', name: 'Santali', nativeName: 'ᱥᱟᱱᱛᱟᱲᱤ', dir: 'ltr', status: 'core' },
]

export function getLanguageMeta(code) {
  return SUPPORTED_LANGUAGES.find((l) => l.code === code) || SUPPORTED_LANGUAGES[0]
}
