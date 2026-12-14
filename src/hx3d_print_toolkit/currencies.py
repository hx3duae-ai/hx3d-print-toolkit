"""ISO 4217 currency selection, Arabic/English search and formatting.

Exchange rates are never fetched or guessed. Conversion requires an explicit
rate table supplied by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re
import unicodedata
from collections.abc import Mapping
from typing import Any


@dataclass(frozen=True)
class Currency:
    code: str
    name_en: str
    name_ar: str
    minor_units: int | None
    category: str = "currency"

    def display_name(self, language: str = "en") -> str:
        lang = normalize_language(language)
        return self.name_ar if lang == "ar" else self.name_en


_CURRENCY_ROWS = """AED|UAE dirham|درهم إماراتي|2
XCG|Caribbean guilder|غيلدر كاريبي|2
AFN|Afghan afghani|أفغاني|2
ALL|Albanian lek|ليك ألباني|2
AMD|Armenian dram|درام أرميني|2
AOA|Angolan kwanza|كوانزا أنغولي|2
ARS|Argentine peso|بيزو أرجنتيني|2
AUD|Australian dollar|دولار أسترالي|2
AWG|Aruban florin|فلورن أروبي|2
AZN|Azerbaijani manat|مانات أذربيجاني|2
BAM|Bosnia and Herzegovina convertible mark|مارك بوسني قابل للتحويل|2
BOV|Bolivian Mvdol|مودول بوليفي|2|funds
BBD|Barbadian dollar|دولار بربادوسي|2
BDT|Bangladeshi taka|تاكا بنغلاديشي|2
BHD|Bahraini dinar|دينار بحريني|3
BIF|Burundian franc|فرنك بوروندي|0
BMD|Bermudian dollar|دولار برمودي|2
BND|Brunei dollar|دولار بروناي|2
BOB|Bolivian boliviano|بوليفيانو بوليفي|2
BRL|Brazilian real|ريال برازيلي|2
BSD|Bahamian dollar|دولار باهامي|2
BTN|Bhutanese ngultrum|نغولترم بوتاني|2
BWP|Botswana pula|بولا بوتسوانية|2
BYN|Belarusian ruble|روبل بيلاروسي|2
BZD|Belize dollar|دولار بليزي|2
CAD|Canadian dollar|دولار كندي|2
CDF|Congolese franc|فرنك كونغولي|2
CHE|WIR euro|يورو وير|2|funds
CHF|Swiss franc|فرنك سويسري|2
CHW|WIR franc|فرنك وير|2|funds
CLF|Chilean Unidad de Fomento|وحدة التنمية التشيلية|4|funds
CLP|Chilean peso|بيزو تشيلي|0
CNY|Chinese yuan|يوان صيني|2
COP|Colombian peso|بيزو كولومبي|2
COU|Colombian real value unit|وحدة القيمة الحقيقية الكولومبية|2|funds
CRC|Costa Rican colon|كولون كوستاريكي|2
CUP|Cuban peso|بيزو كوبي|2
CVE|Cape Verdean escudo|إسكودو الرأس الأخضر|2
CZK|Czech koruna|كرونة تشيكية|2
DJF|Djiboutian franc|فرنك جيبوتي|0
DKK|Danish krone|كرونة دنماركية|2
DOP|Dominican peso|بيزو دومينيكاني|2
DZD|Algerian dinar|دينار جزائري|2
EGP|Egyptian pound|جنيه مصري|2
ERN|Eritrean nakfa|ناكفا إريتري|2
ETB|Ethiopian birr|بير إثيوبي|2
EUR|Euro|يورو|2
FJD|Fiji dollar|دولار فيجي|2
FKP|Falkland Islands pound|جنيه جزر فوكلاند|2
GBP|Pound sterling|جنيه إسترليني|2
GEL|Georgian lari|لاري جورجي|2
GHS|Ghanaian cedi|سيدي غاني|2
GIP|Gibraltar pound|جنيه جبل طارق|2
GMD|Gambian dalasi|دالاسي غامبي|2
GNF|Guinean franc|فرنك غيني|0
GTQ|Guatemalan quetzal|كتزال غواتيمالي|2
GYD|Guyanese dollar|دولار غياني|2
HKD|Hong Kong dollar|دولار هونغ كونغ|2
HNL|Honduran lempira|لمبيرا هندوراسي|2
HTG|Haitian gourde|غورد هايتي|2
HUF|Hungarian forint|فورنت مجري|2
IDR|Indonesian rupiah|روبية إندونيسية|2
ILS|Israeli new shekel|شيكل إسرائيلي جديد|2
INR|Indian rupee|روبية هندية|2
IQD|Iraqi dinar|دينار عراقي|3
IRR|Iranian rial|ريال إيراني|2
ISK|Icelandic krona|كرونة آيسلندية|0
JMD|Jamaican dollar|دولار جامايكي|2
JOD|Jordanian dinar|دينار أردني|3
JPY|Japanese yen|ين ياباني|0
KES|Kenyan shilling|شلن كيني|2
KGS|Kyrgyzstani som|سوم قيرغيزستاني|2
KHR|Cambodian riel|ريال كمبودي|2
KMF|Comorian franc|فرنك قمري|0
KPW|North Korean won|وون كوري شمالي|2
KRW|South Korean won|وون كوري جنوبي|0
KWD|Kuwaiti dinar|دينار كويتي|3
KYD|Cayman Islands dollar|دولار جزر كايمان|2
KZT|Kazakhstani tenge|تنغي كازاخستاني|2
LAK|Lao kip|كيب لاوسي|2
LBP|Lebanese pound|ليرة لبنانية|2
LKR|Sri Lankan rupee|روبية سريلانكية|2
LRD|Liberian dollar|دولار ليبيري|2
LSL|Lesotho loti|لوتي ليسوتو|2
LYD|Libyan dinar|دينار ليبي|3
MAD|Moroccan dirham|درهم مغربي|2
MDL|Moldovan leu|ليو مولدوفي|2
MGA|Malagasy ariary|أرياري مدغشقري|2
MKD|Macedonian denar|دينار مقدوني|2
MMK|Myanmar kyat|كيات ميانماري|2
MNT|Mongolian tugrik|توغروغ منغولي|2
MOP|Macanese pataca|باتاكا ماكاوية|2
MRU|Mauritanian ouguiya|أوقية موريتانية|2
MUR|Mauritian rupee|روبية موريشية|2
MVR|Maldivian rufiyaa|روفية مالديفية|2
MWK|Malawian kwacha|كواشا ملاوية|2
MXN|Mexican peso|بيزو مكسيكي|2
MXV|Mexican Investment Unit|وحدة الاستثمار المكسيكية|2|funds
MYR|Malaysian ringgit|رينغيت ماليزي|2
MZN|Mozambican metical|متكال موزمبيقي|2
NAD|Namibian dollar|دولار ناميبي|2
NGN|Nigerian naira|نايرا نيجيرية|2
NIO|Nicaraguan cordoba|كوردوبا نيكاراغوي|2
NOK|Norwegian krone|كرونة نرويجية|2
NPR|Nepalese rupee|روبية نيبالية|2
NZD|New Zealand dollar|دولار نيوزيلندي|2
OMR|Omani rial|ريال عماني|3
PAB|Panamanian balboa|بالبوا بنمي|2
PEN|Peruvian sol|سول بيروفي|2
PGK|Papua New Guinean kina|كينا بابوا غينيا الجديدة|2
PHP|Philippine peso|بيزو فلبيني|2
PKR|Pakistani rupee|روبية باكستانية|2
PLN|Polish zloty|زلوتي بولندي|2
PYG|Paraguayan guarani|غواراني باراغواي|0
QAR|Qatari riyal|ريال قطري|2
RON|Romanian leu|ليو روماني|2
RSD|Serbian dinar|دينار صربي|2
RUB|Russian ruble|روبل روسي|2
RWF|Rwandan franc|فرنك رواندي|0
SAR|Saudi riyal|ريال سعودي|2
SBD|Solomon Islands dollar|دولار جزر سليمان|2
SCR|Seychellois rupee|روبية سيشلية|2
SDG|Sudanese pound|جنيه سوداني|2
SEK|Swedish krona|كرونة سويدية|2
SGD|Singapore dollar|دولار سنغافوري|2
SHP|Saint Helena pound|جنيه سانت هيلينا|2
SLE|Sierra Leonean leone|ليون سيراليوني|2
SOS|Somali shilling|شلن صومالي|2
SRD|Surinamese dollar|دولار سورينامي|2
SSP|South Sudanese pound|جنيه جنوب السودان|2
STN|Sao Tome and Principe dobra|دوبرا ساو تومي وبرينسيب|2
SVC|Salvadoran colon|كولون سلفادوري|2
SYP|Syrian pound|ليرة سورية|2
SZL|Eswatini lilangeni|ليلانغيني إسواتيني|2
THB|Thai baht|بات تايلندي|2
TJS|Tajikistani somoni|ساماني طاجيكي|2
TMT|Turkmenistan manat|مانات تركماني|2
TND|Tunisian dinar|دينار تونسي|3
TOP|Tongan paanga|بانغا تونغي|2
TRY|Turkish lira|ليرة تركية|2
TTD|Trinidad and Tobago dollar|دولار ترينيداد وتوباغو|2
TWD|New Taiwan dollar|دولار تايواني جديد|2
TZS|Tanzanian shilling|شلن تنزاني|2
UAH|Ukrainian hryvnia|هريفنيا أوكرانية|2
UGX|Ugandan shilling|شلن أوغندي|0
USD|US dollar|دولار أمريكي|2
USN|US dollar next day funds|دولار أمريكي لأموال اليوم التالي|2|funds
UYI|Uruguay indexed unit|وحدة أوروغواي المفهرسة|0|funds
UYU|Uruguayan peso|بيزو أوروغواي|2
UYW|Uruguay prepaid unit|وحدة أوروغواي المسبقة|4|funds
UZS|Uzbekistani sum|سوم أوزبكستاني|2
VED|Digital bolivar|بوليفار رقمي|2
VES|Venezuelan bolivar|بوليفار فنزويلي|2
VND|Vietnamese dong|دونغ فيتنامي|0
VUV|Vanuatu vatu|فاتو فانواتي|0
WST|Samoan tala|تالا ساموي|2
XAD|Arab Accounting Dinar|دينار الحساب العربي|2|funds
XAF|Central African CFA franc|فرنك وسط أفريقيا|0
XAG|Silver (troy ounce)|فضة (أونصة تروي)|-|metal
XAU|Gold (troy ounce)|ذهب (أونصة تروي)|-|metal
XBA|European Composite Unit|وحدة أوروبية مركبة|-|special
XBB|European Monetary Unit|وحدة نقدية أوروبية|-|special
XBC|European Unit of Account 9|وحدة الحساب الأوروبية 9|-|special
XBD|European Unit of Account 17|وحدة الحساب الأوروبية 17|-|special
XCD|East Caribbean dollar|دولار شرق الكاريبي|2
XDR|Special Drawing Rights|حقوق السحب الخاصة|-|special
XOF|West African CFA franc|فرنك غرب أفريقيا|0
XPD|Palladium (troy ounce)|بلاديوم (أونصة تروي)|-|metal
XPF|CFP franc|فرنك سي إف بي|0
XPT|Platinum (troy ounce)|بلاتين (أونصة تروي)|-|metal
XSU|SUCRE|سوكري|-|special
XTS|Reserved for testing|رمز مخصص للاختبار|-|special
XUA|African Development Bank Unit of Account|وحدة حساب بنك التنمية الأفريقي|-|special
XXX|No currency|بدون عملة|-|special
YER|Yemeni rial|ريال يمني|2
ZAR|South African rand|راند جنوب أفريقي|2
ZMW|Zambian kwacha|كواشا زامبية|2
ZWG|Zimbabwe Gold|زيغ زيمبابوي|2
"""
CURRENCIES: tuple[Currency, ...] = tuple(
    Currency(code, name_en, name_ar, None if minor == "-" else int(minor),
             category[0] if category else "currency")
    for line in _CURRENCY_ROWS.strip().splitlines()
    for code, name_en, name_ar, minor, *category in (line.split("|"),)
)
_CURRENCY_BY_CODE = {item.code: item for item in CURRENCIES}


def normalize_language(language: str = "en") -> str:
    """Normalize supported calculator language to 'en' or 'ar'."""
    if not isinstance(language, str):
        raise ValueError("language must be 'en' or 'ar'.")
    value = language.strip().lower().replace("_", "-")
    if value == "en" or value.startswith("en-"):
        return "en"
    if value == "ar" or value.startswith("ar-"):
        return "ar"
    raise ValueError("language must be 'en' or 'ar'.")


def get_currency(code: str) -> Currency:
    """Return a currency by ISO 4217 code, case-insensitively."""
    if not isinstance(code, str):
        raise ValueError("currency code must be a three-letter ISO 4217 code.")
    item = _CURRENCY_BY_CODE.get(code.strip().upper())
    if item is None:
        raise ValueError(f"Unsupported currency code: {code!r}.")
    return item


def _search_normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().strip()
    value = value.replace("ـ", "")
    return "".join(ch for ch in value if unicodedata.category(ch) != "Mn")


def search_currencies(query: str, *, language: str = "en",
                      limit: int | None = None) -> tuple[Currency, ...]:
    """Search all supported currencies by code or Arabic/English name."""
    preferred = normalize_language(language)
    if not isinstance(query, str):
        raise ValueError("query must be a string.")
    if limit is not None and (
        isinstance(limit, bool) or not isinstance(limit, int) or limit < 1
    ):
        raise ValueError("limit must be None or a positive integer.")
    needle = _search_normalize(query)
    if not needle:
        results = list(CURRENCIES)
    else:
        matches = []
        for item in CURRENCIES:
            code = item.code.casefold()
            en = _search_normalize(item.name_en)
            ar = _search_normalize(item.name_ar)
            if needle == code:
                rank = 0
            elif code.startswith(needle):
                rank = 1
            elif needle == en or needle == ar:
                rank = 2
            elif en.startswith(needle) or ar.startswith(needle):
                rank = 3
            elif needle in en or needle in ar:
                rank = 4
            else:
                continue
            matches.append((rank, 0 if (ar if preferred == "ar" else en).startswith(needle) else 1, item.code, item))
        results = [entry[3] for entry in sorted(matches)]
    if limit is not None:
        results = results[:limit]
    return tuple(results)


def _decimal_amount(amount: Any) -> Decimal:
    if isinstance(amount, bool) or not isinstance(amount, (int, float, Decimal, str)):
        raise ValueError("amount must be a finite numeric value.")
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise ValueError("amount must be a finite numeric value.") from None
    if not value.is_finite():
        raise ValueError("amount must be a finite numeric value.")
    return value


def format_currency_amount(amount: Any, currency_code: str, *,
                           language: str = "en",
                           native_digits: bool | None = None) -> str:
    """Format an amount with ISO currency precision and localized separators.

    The ISO code is always included to avoid ambiguous symbols.
    """
    currency = get_currency(currency_code)
    lang = normalize_language(language)
    if native_digits is not None and not isinstance(native_digits, bool):
        raise ValueError("native_digits must be True, False, or None.")
    use_native = lang == "ar" if native_digits is None else native_digits
    value = _decimal_amount(amount)
    if currency.minor_units is None:
        raise ValueError(f"{currency.code} has no minor-unit precision for monetary formatting.")
    quantum = Decimal(1).scaleb(-currency.minor_units)
    rounded = value.quantize(quantum, rounding=ROUND_HALF_UP)
    fixed = f"{rounded:,.{currency.minor_units}f}"
    if lang == "ar":
        fixed = fixed.replace(",", "٬").replace(".", "٫")
        suffix = currency.code
    else:
        suffix = currency.code
    if use_native:
        fixed = fixed.translate(str.maketrans("0123456789-", "٠١٢٣٤٥٦٧٨٩−"))
    return f"{fixed} {suffix}"


_LABELS = {
    "en": {
        "calculator": "3D Printing Cost Calculator", "currency": "Currency",
        "search_currency": "Search currencies", "material_cost": "Material cost", "additional_material_cost": "Additional material cost",
        "total_material_cost": "Total material cost",
        "electricity_cost": "Electricity cost", "labor_cost": "Labor cost",
        "machine_cost": "Machine cost", "other_costs": "Other costs",
        "subtotal": "Subtotal", "markup_amount": "Markup",
        "profit_margin_amount": "Gross profit", "total": "Selling price",
        "tax_amount": "Tax", "customer_total": "Customer total",
        "cost_per_item": "Cost per item", "quantity": "Quantity",
        "filament_grams": "Filament (g)", "energy_kwh": "Energy (kWh)",
        "language": "Language", "english": "English", "arabic": "Arabic",
        "critical": "Critical", "warning": "Warning", "info": "Info",
        "passed": "Passed", "blocked": "Blocked",
    },
    "ar": {
        "calculator": "حاسبة تكلفة الطباعة ثلاثية الأبعاد", "currency": "العملة",
        "search_currency": "ابحث عن عملة", "material_cost": "تكلفة المادة", "additional_material_cost": "تكلفة مواد إضافية",
        "total_material_cost": "إجمالي تكلفة المواد",
        "electricity_cost": "تكلفة الكهرباء", "labor_cost": "تكلفة العمل",
        "machine_cost": "تكلفة الطابعة", "other_costs": "تكاليف أخرى",
        "subtotal": "المجموع الفرعي", "markup_amount": "الزيادة السعرية",
        "profit_margin_amount": "الربح الإجمالي", "total": "سعر البيع",
        "tax_amount": "الضريبة", "customer_total": "الإجمالي على العميل",
        "cost_per_item": "تكلفة القطعة", "quantity": "الكمية",
        "filament_grams": "الفيلامنت (غرام)", "energy_kwh": "الطاقة (كيلوواط ساعة)",
        "language": "اللغة", "english": "الإنجليزية", "arabic": "العربية",
        "critical": "حرج", "warning": "تحذير", "info": "معلومة",
        "passed": "اجتاز", "blocked": "متوقف",
    },
}


def get_calculator_labels(language: str = "en") -> dict[str, str]:
    """Return translated calculator field and status labels."""
    return dict(_LABELS[normalize_language(language)])


def format_cost_report(report: Any, currency_code: str | None = None, *,
                       language: str | None = None,
                       native_digits: bool | None = None) -> dict[str, Any]:
    """Create a bilingual-ready presentation of a CostBreakdown-like report.

    Numeric calculations remain unchanged; this only formats monetary display.
    """
    selected_currency = currency_code or getattr(report, "currency_code", None)
    if selected_currency is None:
        raise ValueError("currency_code is required when the cost report has no currency.")
    selected_language = language or getattr(report, "language", "en")
    lang = normalize_language(selected_language)
    currency = get_currency(selected_currency)
    fields = (
        "material_cost", "additional_material_cost", "total_material_cost",
        "electricity_cost", "labor_cost", "machine_cost", "other_costs",
        "subtotal", "markup_amount", "profit_margin_amount", "total",
        "tax_amount", "customer_total", "cost_per_item",
    )
    labels = get_calculator_labels(lang)
    values: dict[str, str] = {}
    for field in fields:
        if hasattr(report, field):
            label_key = field if field in labels else None
            label = labels.get(label_key, field.replace("_", " ").title())
            values[field] = format_currency_amount(
                getattr(report, field), currency.code, language=lang,
                native_digits=native_digits,
            )
    return {
        "language": lang,
        "direction": "rtl" if lang == "ar" else "ltr",
        "currency": {"code": currency.code, "name": currency.display_name(lang)},
        "labels": labels,
        "values": values,
    }


def convert_currency_amount(amount: Any, from_currency: str, to_currency: str,
                            *, exchange_rates: Mapping[str, Any]) -> Decimal:
    """Convert using caller-supplied rates expressed in units per common base.

    Example: {"USD": 1, "AED": 3.6725, "EUR": 0.92}. No rates are fetched,
    cached, or inferred by this package.
    """
    source = get_currency(from_currency)
    target = get_currency(to_currency)
    if not isinstance(exchange_rates, Mapping):
        raise ValueError("exchange_rates must be a mapping of currency codes to rates.")
    normalized: dict[str, Decimal] = {}
    for code, raw_rate in exchange_rates.items():
        item = get_currency(code)
        rate = _decimal_amount(raw_rate)
        if rate <= 0:
            raise ValueError(f"Exchange rate for {item.code} must be greater than zero.")
        normalized[item.code] = rate
    if source.code not in normalized or target.code not in normalized:
        raise ValueError("exchange_rates must include both source and target currencies.")
    value = _decimal_amount(amount)
    try:
        result = (value / normalized[source.code]) * normalized[target.code]
    except (InvalidOperation, ZeroDivisionError):
        raise ValueError("Currency conversion could not be calculated.") from None
    if not result.is_finite():
        raise ValueError("Currency conversion result is not finite.")
    return result
