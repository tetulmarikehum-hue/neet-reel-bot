"""All reel copy in one place. screen = on-screen Hinglish (Anton font, UPPERCASE looks best, *word* = accent colour);
voice = Hindi (Devanagari) line for the TTS. Edit freely - nothing else needs to change."""
import random

APP_NAME_DEFAULT = "Your NEET App"

SUBJECTS = {
    "physics":   {"label": "PHYSICS",   "emoji": "⚡", "tags": "#NEETPhysics #NCERTPhysics #NEET2027 #Physics"},
    "chemistry": {"label": "CHEMISTRY", "emoji": "🧪", "tags": "#NEETChemistry #NCERTChemistry #NEET2027 #Chemistry"},
    "biology":   {"label": "BIOLOGY",   "emoji": "🧬", "tags": "#NEETBiology #NCERTBiology #NEET2027 #Biology"},
}

HOOKS = {
    "physics": [
        ("*5 SECOND* ME SOLVE KARO!", "सिर्फ पाँच सेकंड में हल करके दिखाओ!"),
        ("NEET PHYSICS: YE *GALTI* MAT KARNA!", "नीट फिजिक्स में ये गलती मत करना!"),
        ("BAHUT SE STUDENTS YAHAN *ATAK* JAATE HAIN!", "बहुत से स्टूडेंट्स यहाँ अटक जाते हैं!"),
        ("KYA TUM BATA PAOGE? *COMMENT* KARO!", "क्या तुम बता पाओगे? कमेंट में लिखो!"),
        ("FORMULA YAAD HAI? *TEST* HO JAYEGA!", "फॉर्मूला याद है? अभी टेस्ट हो जाएगा!"),
        ("NCERT PHYSICS KA *EK LINE* WALA TRAP!", "एनसीईआरटी फिजिक्स की एक लाइन वाला ट्रैप!"),
        ("PHYSICS ME *FULL MARKS* CHAHIYE? DEKHO!", "फिजिक्स में पूरे नंबर चाहिए? तो ये देखो!"),
        ("SIRF *TOPPERS* SAHI KARTE HAIN YE!", "ये सवाल सिर्फ टॉपर्स सही करते हैं!"),
    ],
    "chemistry": [
        ("YE *REACTION* BATAO, 5 SECOND!", "ये रिएक्शन बताओ, सिर्फ पाँच सेकंड!"),
        ("NEET CHEMISTRY ME *YE* PAKKA AATA HAI!", "नीट केमिस्ट्री में ऐसे सवाल पक्का आते हैं!"),
        ("NCERT PADHA HAI? *PROVE* KARO!", "एनसीईआरटी पढ़ा है? तो साबित करो!"),
        ("PEHLE YE *SOLVE* KARO, PHIR AAGE BADHO!", "पहले ये सवाल सॉल्व करो, फिर आगे बढ़ो!"),
        ("CHEMISTRY ME *EK OPTION* SABKO FASATA HAI!", "केमिस्ट्री में एक ऑप्शन सबको फँसाता है!"),
        ("YE *CONCEPT* CLEAR TO NEET CLEAR!", "ये कॉन्सेप्ट क्लियर तो नीट क्लियर!"),
        ("CHEMISTRY ME *EASY* MARKS? PEHLE YE DEKHO!", "केमिस्ट्री में आसान नंबर चाहिए? पहले ये देखो!"),
        ("SAHI JAWAB *COMMENT* ME LIKHO!", "सही जवाब कमेंट में लिखो!"),
    ],
    "biology": [
        ("BIOLOGY = *NCERT* LINE BY LINE!", "बायोलॉजी मतलब एनसीईआरटी लाइन बाय लाइन!"),
        ("YE *EK WORD* TUMHARE 4 MARKS KHA JAYEGA!", "एक शब्द तुम्हारे चार नंबर खा सकता है!"),
        ("NEET BIOLOGY: *180 MARKS* KA KHEL!", "नीट बायोलॉजी, एक सौ अस्सी नंबर का खेल!"),
        ("NCERT SE *SEEDHA* QUESTION, BATAO?", "एनसीईआरटी से सीधा सवाल, बताओ?"),
        ("BIOLOGY ME *CONFUSE* HO GAYE? YE DEKHO!", "बायोलॉजी में कन्फ्यूज़ हो जाते हो? ये देखो!"),
        ("KYA TUMHE *YE* PAKKA PATA HAI?", "क्या तुम्हें ये पक्का पता है?"),
        ("SIRF *3 SECOND* ME ANSWER DO!", "सिर्फ तीन सेकंड में जवाब दो!"),
        ("NCERT KI *YE LINE* YAAD HAI?", "एनसीईआरटी की ये लाइन याद है?"),
    ],
}

THINK_LINES = [
    ("COMMENT ME APNA *ANSWER* LIKHO!", "कमेंट में अपना जवाब लिखो! पाँच सेकंड हैं!"),
    ("*A, B, C* YA *D*? SOCHO!", "ए, बी, सी या डी? जल्दी सोचो!"),
    ("*TIME* SHURU! JAWAB BATAO!", "टाइम शुरू! जवाब बताओ!"),
]

REVEAL_VOICE = ["सही जवाब है, ऑप्शन {L}!", "जवाब है ऑप्शन {L}!", "ऑप्शन {L} सही है!"]

CTA_VOICE = ("हमारा ऐप पूरी तरह एनसीईआरटी बेस्ड है। रोज़ ऐसे सवाल प्रैक्टिस करने के लिए अभी डाउनलोड करो!")
CTA_SCREEN = ["100% NCERT BASED", "DAILY NEET PRACTICE", "DOWNLOAD NOW"]


def pick(seq, rnd=random):
    return rnd.choice(seq)
