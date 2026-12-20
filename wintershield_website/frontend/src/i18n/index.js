import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import { getLanguageMeta } from './languages'

export const LANG_STORAGE_KEY = 'ws_lang_v1'

const en = {
  nav: {
    journey: 'Journey Command',
    map: 'Fog Corridor Map',
    about: 'About',
    replayIntro: 'Replay Intro',
    refresh: 'Refresh journey data',
    lightMode: 'Switch to Light Mode',
    darkMode: 'Switch to Dark Mode',
    language: 'Language',
  },
  hero: {
    headline: 'Will you catch your connecting train?',
    subtitle:
      'WinterShield AI discovers direct and connecting trains across India, predicts winter fog delays independently, and shows whether your transfer is safe.',
    cap1: 'Automatic connecting-train discovery',
    cap2: 'Corridor fog & visibility forecasts',
    cap3: 'Live station-by-station replay',
  },
  planner: {
    title: 'Plan your journey',
    subtitle: 'Search direct & connecting trains from station to station, upload your ticket, or enter train numbers manually.',
    tabDiscover: 'Find Trains',
    tabUpload: 'Upload Ticket',
    tabManual: 'Manual Entry',
    from: 'From Station',
    to: 'To Station',
    date: 'Journey Date',
    preferredTime: 'Preferred Departure (optional)',
    transferTime: 'Platform Transfer Time (min)',
    searchBtn: 'Search Journeys',
    searching: 'Finding direct & connecting trains...',
    directHeading: 'Direct Trains',
    connectingHeading: 'Recommended Connecting Journeys',
    inspectForecast: 'Check Fog & Connection Risk',
    seatUnavailable: 'Live seat availability unavailable',
    checkIrctc: 'Check on IRCTC',
  },
  verdict: {
    safe: 'Your connection looks safe.',
    tight: 'Your connection is tight. Allow for a quick transfer.',
    highRisk: 'Your connection is at high risk.',
    missed: 'You are unlikely to make this connection.',
    unknown: 'We cannot determine the connection risk with the available information.',
    viewAlternatives: 'View Alternative Trains',
    viewDetails: 'View prediction details',
    hideDetails: 'Hide prediction details',
    fogRisk: 'Fog risk along your route',
  },
  tabs: {
    timeline: 'Journey Timeline',
    analytics: 'Weather & Delay',
    alternatives: 'Alternative Trains',
  },
}

// Core UI translations across all 22 Eighth Schedule Indian languages (falls back to English for extended secondary strings)
const resources = {
  en: { translation: en },
  hi: {
    translation: {
      nav: { journey: 'यात्रा कमांड', map: 'कोहरा कॉरिडोर मानचित्र', about: 'परिचय', replayIntro: 'इंट्रो फिर देखें', refresh: 'यात्रा डेटा रीफ्रेश करें' },
      hero: { headline: 'क्या आप अपनी कनेक्टिंग ट्रेन पकड़ पाएंगे?', subtitle: 'WinterShield AI भारत भर में सीधी और कनेक्टिंग ट्रेनें खोजता है, सर्दियों के कोहरे की देरी का पूर्वानुमान लगाता है और बताता है कि आपका ट्रांसफर सुरक्षित है या नहीं।' },
      planner: { title: 'अपनी यात्रा की योजना बनाएं', tabDiscover: 'ट्रेन खोजें', tabUpload: 'टिकट अपलोड करें', tabManual: 'मैनुअल प्रविष्टि', from: 'प्रारंभिक स्टेशन', to: 'गंतव्य स्टेशन', date: 'यात्रा तिथि', searchBtn: 'यात्रा खोजें', directHeading: 'सीधी ट्रेनें', connectingHeading: 'सुझाई गई कनेक्टिंग यात्राएं', inspectForecast: 'कोहरा और कनेक्शन जोखिम जांचें', seatUnavailable: 'लाइव सीट उपलब्धता अनुपलब्ध है' },
      verdict: { safe: 'आपका कनेक्शन सुरक्षित लग रहा है।', tight: 'आपका कनेक्शन कम समय का है। तेज़ी से ट्रांसफर करें।', highRisk: 'आपका कनेक्शन उच्च जोखिम में है।', missed: 'आपके इस कनेक्शन को पकड़ने की संभावना कम है।', viewAlternatives: 'वैकल्पिक ट्रेनें देखें', viewDetails: 'पूर्वानुमान विवरण देखें', hideDetails: 'विवरण छिपाएं' },
      tabs: { timeline: 'यात्रा समयरेखा', analytics: 'मौसम और देरी', alternatives: 'वैकल्पिक ट्रेनें' },
    },
  },
  te: {
    translation: {
      nav: { journey: 'ప్రయాణ కమాండ్', map: 'పొగమంచు కారిడార్ మ్యాప్', about: 'గురించి', replayIntro: 'ఇంట్రో మళ్లీ చూడండి' },
      hero: { headline: 'మీరు మీ కనెక్టింగ్ రైలును అందుకోగలరా?', subtitle: 'WinterShield AI నేరుగా మరియు కనెక్టింగ్ రైళ్లను కనుగొంటుంది, పొగమంచు ఆలస్యాలను అంచనా వేస్తుంది మరియు మీ బదిలీ సురక్షితమో కాదో చెబుతుంది.' },
      planner: { title: 'మీ ప్రయాణాన్ని ప్లాన్ చేయండి', tabDiscover: 'రైళ్లను కనుగొనండి', tabUpload: 'టికెట్ అప్‌లోడ్', tabManual: 'మాన్యువల్ ఎంట్రీ', from: 'ప్రారంభ స్టేషన్', to: 'గమ్యస్థాన స్టేషన్', date: 'ప్రయాణ తేదీ', searchBtn: 'ప్రయాణాలు శోధించండి', directHeading: 'నేరుగా వెళ్లే రైళ్లు', connectingHeading: 'సిఫార్సు చేసిన కనెక్టింగ్ ప్రయాణాలు', seatUnavailable: 'లైవ్ సీట్ల లభ్యత అందుబాటులో లేదు' },
      verdict: { safe: 'మీ కనెక్షన్ సురక్షితంగా కనిపిస్తోంది.', tight: 'మీ కనెక్షన్ సమయం తక్కువగా ఉంది.', highRisk: 'మీ కనెక్షన్ అధిక ప్రమాదంలో ఉంది.', missed: 'మీరు ఈ కనెక్షన్‌ను అందుకోవడం కష్టం.', viewAlternatives: 'ప్రత్యామ్నాయ రైళ్లను చూడండి', viewDetails: 'అంచనా వివరాలను చూడండి', hideDetails: 'వివరాలను దాచు' },
      tabs: { timeline: 'ప్రయాణ టైమ్‌లైన్', analytics: 'వాతావరణం & ఆలస్యం', alternatives: 'ప్రత్యామ్నాయ రైళ్లు' },
    },
  },
  ta: {
    translation: {
      nav: { journey: 'பயணக் கட்டளை', map: 'பனிப் பாதை வரைபடம்', about: 'பற்றி', replayIntro: 'அறிமுகத்தை மீண்டும் இயக்கு' },
      hero: { headline: 'உங்கள் இணைப்பு ரயிலை பிடிக்க முடியுமா?' },
      planner: { title: 'உங்கள் பயணத்தைத் திட்டமிடுங்கள்', tabDiscover: 'ரயில்களைக் கண்டறி', tabUpload: 'டிக்கெட் பதிவேற்று', tabManual: 'கைமுறை உள்ளீடு', from: 'புறப்படும் நிலையம்', to: 'சேரும் நிலையம்', date: 'பயண தேதி', searchBtn: 'பயணங்களைத் தேடு', seatUnavailable: 'நேரடி இருக்கை கிடைக்கும் நிலை இல்லை' },
      verdict: { safe: 'உங்கள் இணைப்பு பாதுகாப்பாக உள்ளது.', tight: 'உங்கள் இணைப்பு நேரம் குறைவாக உள்ளது.', highRisk: 'உங்கள் இணைப்பு அதிக ஆபத்தில் உள்ளது.', missed: 'இந்த இணைப்பு ரயிலைப் பிடிப்பது கடினம்.', viewAlternatives: 'மாற்று ரயில்களைக் காண்க', viewDetails: 'கணிப்பு விவரங்களைக் காண்க', hideDetails: 'விவரங்களை மறை' },
      tabs: { timeline: 'பயண காலவரிசை', analytics: 'வானிலை & தாமதம்', alternatives: 'மாற்று ரயில்கள்' },
    },
  },
  bn: {
    translation: {
      nav: { journey: 'যাত্রা কমান্ড', map: 'কুয়াশা করিডোর মানচিত্র', about: 'সম্পর্কে' },
      hero: { headline: 'আপনি কি আপনার কানেক্টিং ট্রেন ধরতে পারবেন?' },
      planner: { title: 'আপনার যাত্রা পরিকল্পনা করুন', tabDiscover: 'ট্রেন খুঁজুন', tabUpload: 'টিকিট আপলোড', tabManual: 'ম্যানুয়াল এন্ট্রি', from: 'শুরুর স্টেশন', to: 'গন্তব্য স্টেশন', date: 'যাত্রার তারিখ', searchBtn: 'যাত্রা খুঁজুন', seatUnavailable: 'লাইভ আসন উপলব্ধতা পাওয়া যায়নি' },
      verdict: { safe: 'আপনার সংযোগ নিরাপদ মনে হচ্ছে।', viewAlternatives: 'বিকল্প ট্রেন দেখুন', viewDetails: 'পূর্বাভাসের বিবরণ দেখুন', hideDetails: 'বিবরণ লুকান' },
      tabs: { timeline: 'যাত্রার সময়রেখা', analytics: 'আবহাওয়া ও বিলম্ব', alternatives: 'বিকল্প ট্রেন' },
    },
  },
  mr: {
    translation: {
      nav: { journey: 'प्रवास कमांड', map: 'धुके कॉरिडॉर नकाशा', about: 'माहिती' },
      hero: { headline: 'तुम्ही तुमची कनेक्टिंग ट्रेन पकडू शकाल का?' },
      planner: { title: 'तुमच्या प्रवासाचे नियोजन करा', tabDiscover: 'ट्रेन शोधा', tabUpload: 'तिकीट अपलोड करा', tabManual: 'मॅन्युअल नोंद', from: 'सुरुवातीचे स्थानक', to: 'गंतव्य स्थानक', date: 'प्रवास तारीख', searchBtn: 'प्रवास शोधा', seatUnavailable: 'थेट आसन उपलब्धता उपलब्ध नाही' },
      verdict: { safe: 'तुमचे कनेक्शन सुरक्षित दिसत आहे.', viewAlternatives: 'पर्यायी ट्रेन पहा', viewDetails: 'अंदाज तपशील पहा', hideDetails: 'तपशील लपवा' },
      tabs: { timeline: 'प्रवास टाइमलाइन', analytics: 'हवामान व विलंब', alternatives: 'पर्यायी ट्रेन' },
    },
  },
  gu: {
    translation: {
      nav: { journey: 'મુસાફરી કમાન્ડ', map: 'ધુમ્મસ કોરિડોર નકશો', about: 'વિશે' },
      hero: { headline: 'શું તમે તમારી કનેક્ટિંગ ટ્રેન પકડી શકશો?' },
      planner: { title: 'તમારી મુસાફરીની યોજના બનાવો', tabDiscover: 'ટ્રેન શોધો', tabUpload: 'ટિકિટ અપલોડ કરો', tabManual: 'મેન્યુઅલ એન્ટ્રી', from: 'પ્રારંભિક સ્ટેશન', to: 'ગંતવ્ય સ્ટેશન', date: 'મુસાફરીની તારીખ', searchBtn: 'મુસાફરી શોધો', seatUnavailable: 'લાઇવ સીટ ઉપલબ્ધતા ઉપલબ્ધ નથી' },
      verdict: { safe: 'તમારું કનેક્શન સુરક્ષિત લાગે છે.', viewAlternatives: 'વૈકલ્પિક ટ્રેનો જુઓ', viewDetails: 'આગાહીની વિગતો જુઓ' },
      tabs: { timeline: 'મુસાફરી સમયરેખા', analytics: 'હવામાન અને વિલંબ', alternatives: 'વૈકલ્પિક ટ્રેનો' },
    },
  },
  kn: {
    translation: {
      nav: { journey: 'ಪ್ರಯಾಣ ಕಮಾಂಡ್', map: 'ಮಂಜು ಕಾರಿಡಾರ್ ನಕ್ಷೆ', about: 'ಬಗ್ಗೆ' },
      hero: { headline: 'ನಿಮ್ಮ ಕನೆಕ್ಟಿಂಗ್ ರೈಲನ್ನು ಹಿಡಿಯಲು ಸಾಧ್ಯವೇ?' },
      planner: { title: 'ನಿಮ್ಮ ಪ್ರಯಾಣವನ್ನು ಯೋಜಿಸಿ', tabDiscover: 'ರೈಲುಗಳನ್ನು ಹುಡುಕಿ', tabUpload: 'ಟಿಕೆಟ್ ಅಪ್‌ಲೋಡ್', tabManual: 'ಕೈಪಿಡಿ ನಮೂದು', from: 'ಹೊರಡುವ ನಿಲ್ದಾಣ', to: 'ತಲುಪುವ ನಿಲ್ದಾಣ', date: 'ಪ್ರಯಾಣ ದಿನಾಂಕ', searchBtn: 'ಪ್ರಯಾಣ ಹುಡುಕಿ', seatUnavailable: 'ಲೈವ್ ಸೀಟ್ ಲಭ್ಯತೆ ಲಭ್ಯವಿಲ್ಲ' },
      verdict: { safe: 'ನಿಮ್ಮ ಸಂಪರ್ಕ ಸುರಕ್ಷಿತವಾಗಿದೆ.', viewAlternatives: 'ಪರ್ಯಾಯ ರೈಲುಗಳನ್ನು ನೋಡಿ', viewDetails: 'ಮುನ್ಸೂಚನೆ ವಿವರಗಳನ್ನು ನೋಡಿ' },
      tabs: { timeline: 'ಪ್ರಯಾಣದ ಟೈಮ್‌ಲೈನ್', analytics: 'ಹವಾಮಾನ ಮತ್ತು ವಿಳಂಬ', alternatives: 'ಪರ್ಯಾಯ ರೈಲುಗಳು' },
    },
  },
  ml: {
    translation: {
      nav: { journey: 'യാത്രാ കമാൻഡ്', map: 'മഞ്ഞ് കോറിഡോർ മാപ്പ്', about: 'വിവരണം' },
      hero: { headline: 'നിങ്ങളുടെ കണക്റ്റിംഗ് ട്രെയിൻ പിടിക്കാൻ കഴിയുമോ?' },
      planner: { title: 'നിങ്ങളുടെ യാത്ര ആസൂത്രണം ചെയ്യുക', tabDiscover: 'ട്രെയിനുകൾ കണ്ടെത്തുക', tabUpload: 'ടിക്കറ്റ് അപ്‌ലോഡ്', tabManual: 'മാനുവൽ എൻട്രി', from: 'പുറപ്പെടുന്ന സ്റ്റേഷൻ', to: 'ലക്ഷ്യസ്ഥാനം', date: 'യാത്രാ തീയതി', searchBtn: 'യാത്രകൾ തിരയുക', seatUnavailable: 'തത്സമയ സീറ്റ് ലഭ്യത ലഭ്യമല്ല' },
      verdict: { safe: 'നിങ്ങളുടെ കണക്ഷൻ സുരക്ഷിതമാണെന്ന് തോന്നുന്നു.', viewAlternatives: 'ബദൽ ട്രെയിനുകൾ കാണുക', viewDetails: 'പ്രവചന വിവരങ്ങൾ കാണുക' },
      tabs: { timeline: 'യാത്രാ ടൈംലൈൻ', analytics: 'കാലാവസ്ഥ & വൈകൽ', alternatives: 'ബദൽ ട്രെയിനുകൾ' },
    },
  },
  pa: {
    translation: {
      nav: { journey: 'ਯਾਤਰਾ ਕਮਾਂਡ', map: 'ਧੁੰਦ ਕੋਰੀਡੋਰ ਨਕਸ਼ਾ', about: 'ਬਾਰੇ' },
      hero: { headline: 'ਕੀ ਤੁਸੀਂ ਆਪਣੀ ਕਨੈਕਟਿੰਗ ਟ੍ਰੇਨ ਫੜ ਸਕੋਗੇ?' },
      planner: { title: 'ਆਪਣੀ ਯਾਤਰਾ ਦੀ ਯੋਜਨਾ ਬਣਾਓ', tabDiscover: 'ਟ੍ਰੇਨਾਂ ਲੱਭੋ', tabUpload: 'ਟਿਕਟ ਅਪਲੋਡ', tabManual: 'ਮੈਨੁਅਲ ਐਂਟਰੀ', from: 'ਸ਼ੁਰੂਆਤੀ ਸਟੇਸ਼ਨ', to: 'ਮੰਜ਼ਿਲ ਸਟੇਸ਼ਨ', date: 'ਯਾਤਰਾ ਦੀ ਮਿਤੀ', searchBtn: 'ਯਾਤਰਾਵਾਂ ਖੋਜੋ', seatUnavailable: 'ਲਾਈਵ ਸੀਟ ਉਪਲਬਧਤਾ ਉਪਲਬਧ ਨਹੀਂ ਹੈ' },
      verdict: { safe: 'ਤੁਹਾਡਾ ਕਨੈਕਸ਼ਨ ਸੁਰੱਖਿਅਤ ਲੱਗਦਾ ਹੈ।', viewAlternatives: 'ਵਿਕਲਪਿਕ ਟ੍ਰੇਨਾਂ ਵੇਖੋ', viewDetails: 'ਭਵਿੱਖਬਾਣੀ ਵੇਰਵੇ ਵੇਖੋ' },
      tabs: { timeline: 'ਯਾਤਰਾ ਸਮਾਂ-ਰੇਖਾ', analytics: 'ਮੌਸਮ ਅਤੇ ਦੇਰੀ', alternatives: 'ਵਿਕਲਪਿਕ ਟ੍ਰੇਨਾਂ' },
    },
  },
  or: {
    translation: {
      nav: { journey: 'ଯାତ୍ରା କମାଣ୍ଡ', map: 'କୁହୁଡ଼ି କରିଡର ମାନଚିତ୍ର', about: 'ବିଷୟରେ' },
      hero: { headline: 'ଆପଣ ଆପଣଙ୍କ ସଂଯୋଗୀକରଣ ଟ୍ରେନ୍ ଧରିପାରିବେ କି?' },
      planner: { title: 'ଆପଣଙ୍କ ଯାତ୍ରା ଯୋଜନା କରନ୍ତୁ', tabDiscover: 'ଟ୍ରେନ୍ ଖୋଜନ୍ତୁ', tabUpload: 'ଟିକେଟ୍ ଅପଲୋଡ୍', tabManual: 'ମାନୁଆଲ୍ ଏଣ୍ଟ୍ରି', searchBtn: 'ଯାତ୍ରା ଖୋଜନ୍ତୁ', seatUnavailable: 'ଲାଇଭ୍ ସିଟ୍ ଉପଲବ୍ଧତା ଉପଲବ୍ଧ ନାହିଁ' },
      verdict: { safe: 'ଆପଣଙ୍କ ସଂଯୋଗ ସୁରକ୍ଷିତ ଅଛି।', viewAlternatives: 'ବିକଳ୍ପ ଟ୍ରେନ୍ ଦେଖନ୍ତୁ' },
    },
  },
  as: {
    translation: {
      nav: { journey: 'যাত্ৰা কমাণ্ড', map: 'কুঁৱলী কৰিডৰ মানচিত্ৰ', about: 'বিষয়ে' },
      hero: { headline: 'আপুনি আপোনাৰ সংযোগী ৰেল ধৰিব পাৰিবনে?' },
      planner: { title: 'আপোনাৰ যাত্ৰাৰ পৰিকল্পনা কৰক', tabDiscover: 'ৰেল বিচাৰক', tabUpload: 'টিকট আপলোড', tabManual: 'মেনুৱেল এণ্ট্ৰি', searchBtn: 'যাত্ৰা বিচাৰক', seatUnavailable: 'লাইভ আসন উপলব্ধ নহয়' },
      verdict: { safe: 'আপোনাৰ সংযোগ সুৰক্ষিত যেন লাগিছে।', viewAlternatives: 'বিকল্প ৰেল চাওক' },
    },
  },
  ur: {
    translation: {
      nav: { journey: 'سفر کمانڈ', map: 'دھند کوریڈور نقشہ', about: 'تعارف', replayIntro: 'انٹرو دوبارہ دیکھیں' },
      hero: { headline: 'کیا آپ اپنی کنیکٹنگ ٹرین پکڑ سکیں گے؟', subtitle: 'WinterShield AI پورے بھارت میں براہِ راست اور کنیکٹنگ ٹرینیں تلاش کرتا ہے اور سردیوں کی دھند میں تاخیر کی پیش گوئی کرتا ہے۔' },
      planner: { title: 'اپنے سفر کی منصوبہ بندی کریں', tabDiscover: 'ٹرینیں تلاش کریں', tabUpload: 'ٹکٹ اپ لوڈ کریں', tabManual: 'دستی اندراج', from: 'روانگی اسٹیشن', to: 'منزل اسٹیشن', date: 'سفر کی تاریخ', searchBtn: 'سفر تلاش کریں', directHeading: 'براہِ راست ٹرینیں', connectingHeading: 'تجویز کردہ کنیکٹنگ سفر', seatUnavailable: 'لائیو سیٹ کی دستیابی دستیاب نہیں ہے' },
      verdict: { safe: 'آپ کا کنکشن محفوظ نظر آتا ہے۔', tight: 'آپ کے کنکشن کا وقت کم ہے۔', highRisk: 'آپ کا کنکشن زیادہ خطرے میں ہے۔', missed: 'آپ کا یہ کنکشن چھوٹنے کا امکان ہے۔', viewAlternatives: 'متبادل ٹرینیں دیکھیں', viewDetails: 'پیش گوئی کی تفصیلات دیکھیں', hideDetails: 'تفصیلات چھپائیں' },
      tabs: { timeline: 'سفر کی ٹائم لائن', analytics: 'موسم اور تاخیر', alternatives: 'متبادل ٹرینیں' },
    },
  },
  ks: {
    translation: {
      nav: { journey: 'سفر کمانڈ', map: 'دھند نقشہ', about: 'متعلق' },
      hero: { headline: 'کیا تُہیہ پَنٕن کنیکٹنگ ٹرین پکڑِتھ ہٮ۪کِو؟' },
      planner: { title: 'پنن سفر منصوبہ بناوِو', tabDiscover: 'ٹرین ژھارِو', tabUpload: 'ٹکٹ اپ لوڈ', searchBtn: 'سفر ژھارِو', seatUnavailable: 'لائیو سیٹ دستیاب چھنہ' },
      verdict: { viewAlternatives: 'متبادل ٹرینیں وُچھِو' },
    },
  },
  sd: {
    translation: {
      nav: { journey: 'سفر ڪمانڊ', map: 'ڌنڌ ڪوريڊور نقشو', about: 'بابت' },
      hero: { headline: 'ڇا توهان پنهنجي ڪنيڪٽنگ ٽرين پڪڙي سگهندا؟' },
      planner: { title: 'پنهنجي سفر جي رٿابندي ڪريو', tabDiscover: 'ٽرينون ڳوليو', tabUpload: 'ٽڪيٽ اپلوڊ', searchBtn: 'سفر ڳوليو', seatUnavailable: 'لائيو سيٽ جي دستيابي موجود ناهي' },
      verdict: { viewAlternatives: 'متبادل ٽرينون ڏسو' },
    },
  },
  sa: {
    translation: {
      nav: { journey: 'यात्रा निर्देशः', map: 'धूमिका मार्गचित्रम्', about: 'विषये' },
      hero: { headline: 'किं भवान् संयोगरेलयानं प्राप्स्यति?' },
      planner: { title: 'स्वयात्रां कल्पयतु', tabDiscover: 'रेलयानम् अन्विषतु', tabUpload: 'टिकटपत्रं आरोपयतु', searchBtn: 'यात्रां अन्विषतु' },
      verdict: { safe: 'भवतः संयोगः सुरक्षितः दृश्यते।', viewAlternatives: 'वैकल्पिकरेलानि पश्यतु' },
    },
  },
  ne: {
    translation: {
      nav: { journey: 'यात्रा कमाण्ड', map: 'कुहिरो करिडोर नक्सा', about: 'बारेमा' },
      hero: { headline: 'के तपाईं आफ्नो कनेक्टिङ ट्रेन भेटाउनुहुनेछ?' },
      planner: { title: 'आफ्नो यात्राको योजना बनाउनुहोस्', tabDiscover: 'ट्रेन खोज्नुहोस्', tabUpload: 'टिकट अपलोड', tabManual: 'म्यानुअल प्रविष्टि', searchBtn: 'यात्रा खोज्नुहोस्', seatUnavailable: 'लाइभ सिट उपलब्धता उपलब्ध छैन' },
      verdict: { safe: 'तपाईंको जडान सुरक्षित देखिन्छ।', viewAlternatives: 'वैकल्पिक ट्रेनहरू हेर्नुहोस्' },
    },
  },
  kok: {
    translation: {
      nav: { journey: 'प्रवास कमांड', map: 'धुकें कॉरिडॉर नकाशा', about: 'विशीं' },
      hero: { headline: 'तुमी तुमची कनेक्टिंग ट्रेन धरूंक शकतले काय?' },
      planner: { title: 'तुमच्या प्रवासाचें नियोजन करात', tabDiscover: 'ट्रेन सोदात', tabUpload: 'तिकीट अपलोड', searchBtn: 'प्रवास सोदात' },
      verdict: { viewAlternatives: 'पर्यायी ट्रेन पळयात' },
    },
  },
  mai: {
    translation: {
      nav: { journey: 'यात्रा कमांड', map: 'कुहासा कॉरिडोर नक्सा', about: 'परिचय' },
      hero: { headline: 'की अहाँ अपन कनेक्टिंग ट्रेन पकड़ि सकब?' },
      planner: { title: 'अपन यात्राक योजना बनाउ', tabDiscover: 'ट्रेन खोजू', tabUpload: 'टिकट अपलोड', searchBtn: 'यात्रा खोजू' },
      verdict: { viewAlternatives: 'वैकल्पिक ट्रेन देखू' },
    },
  },
  doi: {
    translation: {
      nav: { journey: 'जातरा कमांड', map: 'धुंध नक्शा', about: 'बारे च' },
      hero: { headline: 'क्या तुस अपनी कनेक्टिंग ट्रेन पकड़ी सकदे ओ?' },
      planner: { title: 'अपनी जातरा दी योजना बनाओ', tabDiscover: 'ट्रेन लब्भो', tabUpload: 'टिकट अपलोड', searchBtn: 'जातरा लब्भो' },
      verdict: { viewAlternatives: 'वैकल्पिक ट्रेनां दिक्खो' },
    },
  },
  brx: {
    translation: {
      nav: { journey: 'दावबायनाय कमान्ड', map: 'कुवासा मेप', about: 'सोमोन्दै' },
      hero: { headline: 'नोंथाङा गावनि कनेक्टिं ट्रेनखौ हमनो हागोन ना?' },
      planner: { title: 'नोंथांनि दावबायनायखौ सानाय ला', tabDiscover: 'ट्रेन नागिर', tabUpload: 'टिकट आपलोड', searchBtn: 'दावबायनाय नागिर' },
    },
  },
  mni: {
    translation: {
      nav: { journey: 'খোঙচৎ কমান্ড', map: 'লৈচিল কোরিদোর মেপ', about: 'মরমদা' },
      hero: { headline: 'নহাক্না নহাক্কী কনেক্তিং ত্রেন ফংবা ঙমগদ্রা?' },
      planner: { title: 'নহাক্কী খোঙচৎ থৌরাং তৌউ', tabDiscover: 'ত্রেন থিউ', tabUpload: 'তিকেত অপলোদ', searchBtn: 'খোঙচৎ থিউ' },
    },
  },
  sat: {
    translation: {
      nav: { journey: 'ᱥᱟᱝᱜᱷᱟᱨ ᱠᱚᱢᱟᱱᱰ', map: 'ᱠᱩᱦᱲᱟᱹ ᱱᱚᱠᱥᱟ', about: 'ᱵᱟᱵᱚᱛ' },
      hero: { headline: 'ᱟᱢ ᱟᱢᱟᱜ ᱠᱚᱱᱮᱠᱴᱤᱝ ᱴᱨᱮᱱ ᱮᱢ ᱧᱟᱢ ᱫᱟᱲᱮᱭᱟᱜᱼᱟ ᱥᱮ?' },
      planner: { title: 'ᱟᱢᱟᱜ ᱥᱟᱝᱜᱷᱟᱨ ᱯᱞᱟᱱ ᱢᱮ', tabDiscover: 'ᱴᱨᱮᱱ ᱯᱟᱱᱛᱮ', tabUpload: 'ᱴᱤᱠᱮᱴ ᱟᱯᱞᱳᱰ', searchBtn: 'ᱥᱟᱝᱜᱷᱟᱨ ᱯᱟᱱᱛᱮ' },
    },
  },
}

function getInitialLang() {
  try {
    if (typeof localStorage !== 'undefined') {
      const saved = localStorage.getItem(LANG_STORAGE_KEY)
      if (saved && resources[saved]) return saved
    }
  } catch {
    // Ignore storage errors
  }
  return 'en'
}

export function applyDocumentLanguage(code) {
  if (typeof document === 'undefined') return
  const meta = getLanguageMeta(code)
  document.documentElement.lang = meta.code
  document.documentElement.dir = meta.dir
}

const initialLng = getInitialLang()
applyDocumentLanguage(initialLng)

i18n.use(initReactI18next).init({
  resources,
  lng: initialLng,
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})

i18n.on('languageChanged', (lng) => {
  applyDocumentLanguage(lng)
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(LANG_STORAGE_KEY, lng)
  } catch {
    // Ignore storage errors
  }
})

export default i18n
