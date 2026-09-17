// One-time generator for core translations of the remaining languages.
// Usage: node scripts/gen-locales.mjs   (run once, files are committed after)
import { writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const dir = path.dirname(fileURLToPath(import.meta.url))

const core = {
  mr: {
    name: 'ArthYukti', tagline: 'तुमचा AI व्यवसाय सल्लागार',
    nav: ['डॅशबोर्ड', 'माझा व्यवसाय', 'AI सल्लागार', 'आर्थिक', 'बाजार', 'योजना', 'जोखीम', 'कृती योजना', 'अहवाल', 'किंमती', 'प्रोफाइल', 'अ‍ॅडमिन', 'बाहेर', 'मदत'],
    dashTitle: 'नमस्कार {{name}}', login: 'लॉगिन', signup: 'खाते तयार करा', loading: 'लोड होत आहे…', error: 'काहीतरी चुकले. पुन्हा प्रयत्न करा.', retry: 'पुन्हा प्रयत्न करा', save: 'सेव्ह', cancel: 'रद्द', logout: 'बाहेर',
  },
  ta: {
    name: 'ArthYukti', tagline: 'உங்கள் AI வணிக ஆலோசகர்',
    nav: ['டாஷ்போர்டு', 'என் வணிகம்', 'AI ஆலோசகர்', 'நிதி', 'சந்தை', 'திட்டங்கள்', 'இடர்கள்', 'செயல் திட்டம்', 'அறிக்கைகள்', 'விலைகள்', 'சுயவிவரம்', 'நிர்வாகம்', 'வெளியேறு', 'உதவி'],
    dashTitle: 'வணக்கம் {{name}}', login: 'உள்நுழைவு', signup: 'கணக்கை உருவாக்கு', loading: 'ஏற்றுகிறது…', error: 'ஏதோ தவறு. மீண்டும் முயற்சிக்கவும்.', retry: 'மீண்டும் முயற்சி', save: 'சேமி', cancel: 'ரத்து', logout: 'வெளியேறு',
  },
  te: {
    name: 'ArthYukti', tagline: 'మీ AI వ్యాపార సలహాదారు',
    nav: ['డాష్‌బోర్డ్', 'నా వ్యాపారం', 'AI సలహాదారు', 'ఆర్థిక', 'మార్కెట్', 'పథకాలు', 'ప్రమాదాలు', 'కార్యాచరణ', 'నివేదికలు', 'ధరలు', 'ప్రొఫైల్', 'అడ్మిన్', 'లాగ్ అవుట్', 'సహాయం'],
    dashTitle: 'నమస్కారం {{name}}', login: 'లాగిన్', signup: 'ఖాతా సృష్టించండి', loading: 'లోడ్ అవుతోంది…', error: 'ఏదో తప్పు జరిగింది. మళ్లీ ప్రయత్నించండి.', retry: 'మళ్లీ ప్రయత్నించండి', save: 'సేవ్', cancel: 'రద్దు', logout: 'లాగ్ అవుట్',
  },
  bn: {
    name: 'ArthYukti', tagline: 'আপনার AI ব্যবসা উপদেষ্টা',
    nav: ['ড্যাশবোর্ড', 'আমার ব্যবসা', 'AI উপদেষ্টা', 'আর্থিক', 'বাজার', 'স্কিম', 'ঝুঁকি', 'কর্মপরিকল্পনা', 'রিপোর্ট', 'দাম', 'প্রোফাইল', 'অ্যাডমিন', 'লগ আউট', 'সহায়তা'],
    dashTitle: 'নমস্কার {{name}}', login: 'লগইন', signup: 'অ্যাকাউন্ট তৈরি করুন', loading: 'লোড হচ্ছে…', error: 'কিছু ভুল হয়েছে। আবার চেষ্টা করুন।', retry: 'আবার চেষ্টা', save: 'সেভ', cancel: 'বাতিল', logout: 'লগ আউট',
  },
  gu: {
    name: 'ArthYukti', tagline: 'તમારો AI વ્યવસાય સલાહકાર',
    nav: ['ડેશબોર્ડ', 'મારો વ્યવસાય', 'AI સલાહકાર', 'નાણાકીય', 'બજાર', 'યોજનાઓ', 'જોખમો', 'કાર્ય યોજના', 'અહેવાલો', 'ભાવ', 'પ્રોફાઇલ', 'એડમિન', 'લોગ આઉટ', 'સહાય'],
    dashTitle: 'નમસ્તે {{name}}', login: 'લોગિન', signup: 'ખાતું બનાવો', loading: 'લોડ થાય છે…', error: 'કંઈક ખોટું થયું. ફરી પ્રયાસ કરો.', retry: 'ફરી પ્રયાસ', save: 'સેવ', cancel: 'રદ', logout: 'લોગ આઉટ',
  },
  kn: {
    name: 'ArthYukti', tagline: 'ನಿಮ್ಮ AI ವ್ಯಾಪಾರ ಸಲಹೆಗಾರ',
    nav: ['ಡ್ಯಾಶ್‌ಬೋರ್ಡ್', 'ನನ್ನ ವ್ಯಾಪಾರ', 'AI ಸಲಹೆಗಾರ', 'ಆರ್ಥಿಕ', 'ಮಾರುಕಟ್ಟೆ', 'ಯೋಜನೆಗಳು', 'ಅಪಾಯಗಳು', 'ಕ್ರಿಯಾ ಯೋಜನೆ', 'ವರದಿಗಳು', 'ಬೆಲೆಗಳು', 'ಪ್ರೊಫೈಲ್', 'ನಿರ್ವಾಹಕ', 'ಲಾಗ್ ಔಟ್', 'ಸಹಾಯ'],
    dashTitle: 'ನಮಸ್ಕಾರ {{name}}', login: 'ಲಾಗಿನ್', signup: 'ಖಾತೆ ತೆರೆಯಿರಿ', loading: 'ಲೋಡ್ ಆಗುತ್ತಿದೆ…', error: 'ಏನೋ ತಪ್ಪಾಗಿದೆ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.', retry: 'ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ', save: 'ಉಳಿಸಿ', cancel: 'ರದ್ದು', logout: 'ಲಾಗ್ ಔಟ್',
  },
  ml: {
    name: 'ArthYukti', tagline: 'നിങ്ങളുടെ AI ബിസിനസ് ഉപദേഷ്ടാവ്',
    nav: ['ഡാഷ്ബോർഡ്', 'എന്റെ ബിസിനസ്', 'AI ഉപദേഷ്ടാവ്', 'ധനകാര്യം', 'വിപണി', 'പദ്ധതികൾ', 'അപകടങ്ങൾ', 'പ്രവർത്തന പദ്ധതി', 'റിപ്പോർട്ടുകൾ', 'വിലകൾ', 'പ്രൊഫൈൽ', 'അഡ്മിൻ', 'ലോഗ് ഔട്ട്', 'സഹായം'],
    dashTitle: 'നമസ്കാരം {{name}}', login: 'ലോഗിൻ', signup: 'അക്കൗണ്ട് സൃഷ്ടിക്കുക', loading: 'ലോഡ് ചെയ്യുന്നു…', error: 'എന്തോ പിശക്. വീണ്ടും ശ്രമിക്കുക.', retry: 'വീണ്ടും ശ്രമിക്കുക', save: 'സേവ്', cancel: 'റദ്ദാക്കുക', logout: 'ലോഗ് ഔട്ട്',
  },
  pa: {
    name: 'ArthYukti', tagline: 'ਤੁਹਾਡਾ AI ਕਾਰੋਬਾਰ ਸਲਾਹਕਾਰ',
    nav: ['ਡੈਸ਼ਬੋਰਡ', 'ਮੇਰਾ ਕਾਰੋਬਾਰ', 'AI ਸਲਾਹਕਾਰ', 'ਵਿੱਤ', 'ਬਾਜ਼ਾਰ', 'ਸਕੀਮਾਂ', 'ਜੋਖਮ', 'ਕਾਰਜ ਯੋਜਨਾ', 'ਰਿਪੋਰਟਾਂ', 'ਕੀਮਤਾਂ', 'ਪ੍ਰੋਫਾਈਲ', 'ਐਡਮਿਨ', 'ਲੌਗ ਆਊਟ', 'ਮਦਦ'],
    dashTitle: 'ਸਤ ਸ੍ਰੀ ਅਕਾਲ {{name}}', login: 'ਲੌਗਿਨ', signup: 'ਖਾਤਾ ਬਣਾਓ', loading: 'ਲੋਡ ਹੋ ਰਿਹਾ ਹੈ…', error: 'ਕੁਝ ਗਲਤ ਹੋਇਆ। ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ।', retry: 'ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼', save: 'ਸੇਵ', cancel: 'ਰੱਦ', logout: 'ਲੌਗ ਆਊਟ',
  },
}

const navKeys = ['dashboard', 'business', 'advisor', 'financials', 'market', 'schemes', 'risks', 'action_plan', 'reports', 'prices', 'profile', 'admin', 'logout', 'help']

for (const [code, c] of Object.entries(core)) {
  const json = {
    app: { name: c.name, tagline: c.tagline },
    nav: Object.fromEntries(navKeys.map((k, i) => [k, c.nav[i]])),
    auth: { login: c.login, signup: c.signup },
    dashboard: { title: c.dashTitle },
    common: { loading: c.loading, error: c.error, retry: c.retry, save: c.save, cancel: c.cancel },
  }
  writeFileSync(path.join(dir, '..', 'src', 'i18n', `${code}.json`), JSON.stringify(json, null, 2) + '\n')
  console.log(`wrote ${code}.json`)
}
