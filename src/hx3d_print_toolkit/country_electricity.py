"""Worldwide ISO country list and editable electricity price references."""
from __future__ import annotations
from dataclasses import dataclass
import math
import re

ELECTRICITY_DATA_YEAR = 2026
ELECTRICITY_DATA_KIND = "household_reference"
ELECTRICITY_DATA_SOURCE = "Fatmira, Household electricity price by country (2026), all 141 countries"
ELECTRICITY_DATA_SOURCE_URL = "https://fatmira.com/data/statistics/household-electricity-price-by-country/all/"
COUNTRY_LIST_SOURCE_URL = "https://github.com/datasets/country-list"

# ISO 3166-1 alpha-2: 249 countries, territories and geographical areas.
_COUNTRY_ROWS = """Afghanistan|AF
Albania|AL
Algeria|DZ
American Samoa|AS
Andorra|AD
Angola|AO
Anguilla|AI
Antarctica|AQ
Antigua and Barbuda|AG
Argentina|AR
Armenia|AM
Aruba|AW
Australia|AU
Austria|AT
Azerbaijan|AZ
Bahamas|BS
Bahrain|BH
Bangladesh|BD
Barbados|BB
Belarus|BY
Belgium|BE
Belize|BZ
Benin|BJ
Bermuda|BM
Bhutan|BT
Bolivia, Plurinational State of|BO
Bonaire, Sint Eustatius and Saba|BQ
Bosnia and Herzegovina|BA
Botswana|BW
Bouvet Island|BV
Brazil|BR
British Indian Ocean Territory|IO
Brunei Darussalam|BN
Bulgaria|BG
Burkina Faso|BF
Burundi|BI
Cabo Verde|CV
Cambodia|KH
Cameroon|CM
Canada|CA
Cayman Islands|KY
Central African Republic|CF
Chad|TD
Chile|CL
China|CN
Christmas Island|CX
Cocos (Keeling) Islands|CC
Colombia|CO
Comoros|KM
Congo|CG
Congo, The Democratic Republic of the|CD
Cook Islands|CK
Costa Rica|CR
Croatia|HR
Cuba|CU
Curaçao|CW
Cyprus|CY
Czechia|CZ
Côte d'Ivoire|CI
Denmark|DK
Djibouti|DJ
Dominica|DM
Dominican Republic|DO
Ecuador|EC
Egypt|EG
El Salvador|SV
Equatorial Guinea|GQ
Eritrea|ER
Estonia|EE
Eswatini|SZ
Ethiopia|ET
Falkland Islands (Malvinas)|FK
Faroe Islands|FO
Fiji|FJ
Finland|FI
France|FR
French Guiana|GF
French Polynesia|PF
French Southern Territories|TF
Gabon|GA
Gambia|GM
Georgia|GE
Germany|DE
Ghana|GH
Gibraltar|GI
Greece|GR
Greenland|GL
Grenada|GD
Guadeloupe|GP
Guam|GU
Guatemala|GT
Guernsey|GG
Guinea|GN
Guinea-Bissau|GW
Guyana|GY
Haiti|HT
Heard Island and McDonald Islands|HM
Holy See (Vatican City State)|VA
Honduras|HN
Hong Kong|HK
Hungary|HU
Iceland|IS
India|IN
Indonesia|ID
Iran, Islamic Republic of|IR
Iraq|IQ
Ireland|IE
Isle of Man|IM
Israel|IL
Italy|IT
Jamaica|JM
Japan|JP
Jersey|JE
Jordan|JO
Kazakhstan|KZ
Kenya|KE
Kiribati|KI
Korea, Democratic People's Republic of|KP
Korea, Republic of|KR
Kuwait|KW
Kyrgyzstan|KG
Lao People's Democratic Republic|LA
Latvia|LV
Lebanon|LB
Lesotho|LS
Liberia|LR
Libya|LY
Liechtenstein|LI
Lithuania|LT
Luxembourg|LU
Macao|MO
Madagascar|MG
Malawi|MW
Malaysia|MY
Maldives|MV
Mali|ML
Malta|MT
Marshall Islands|MH
Martinique|MQ
Mauritania|MR
Mauritius|MU
Mayotte|YT
Mexico|MX
Micronesia, Federated States of|FM
Moldova, Republic of|MD
Monaco|MC
Mongolia|MN
Montenegro|ME
Montserrat|MS
Morocco|MA
Mozambique|MZ
Myanmar|MM
Namibia|NA
Nauru|NR
Nepal|NP
Netherlands|NL
New Caledonia|NC
New Zealand|NZ
Nicaragua|NI
Niger|NE
Nigeria|NG
Niue|NU
Norfolk Island|NF
North Macedonia|MK
Northern Mariana Islands|MP
Norway|NO
Oman|OM
Pakistan|PK
Palau|PW
Palestine, State of|PS
Panama|PA
Papua New Guinea|PG
Paraguay|PY
Peru|PE
Philippines|PH
Pitcairn|PN
Poland|PL
Portugal|PT
Puerto Rico|PR
Qatar|QA
Romania|RO
Russian Federation|RU
Rwanda|RW
Réunion|RE
Saint Barthélemy|BL
Saint Helena, Ascension and Tristan da Cunha|SH
Saint Kitts and Nevis|KN
Saint Lucia|LC
Saint Martin (French part)|MF
Saint Pierre and Miquelon|PM
Saint Vincent and the Grenadines|VC
Samoa|WS
San Marino|SM
Sao Tome and Principe|ST
Saudi Arabia|SA
Senegal|SN
Serbia|RS
Seychelles|SC
Sierra Leone|SL
Singapore|SG
Sint Maarten (Dutch part)|SX
Slovakia|SK
Slovenia|SI
Solomon Islands|SB
Somalia|SO
South Africa|ZA
South Georgia and the South Sandwich Islands|GS
South Sudan|SS
Spain|ES
Sri Lanka|LK
Sudan|SD
Suriname|SR
Svalbard and Jan Mayen|SJ
Sweden|SE
Switzerland|CH
Syrian Arab Republic|SY
Taiwan, Province of China|TW
Tajikistan|TJ
Tanzania, United Republic of|TZ
Thailand|TH
Timor-Leste|TL
Togo|TG
Tokelau|TK
Tonga|TO
Trinidad and Tobago|TT
Tunisia|TN
Turkmenistan|TM
Turks and Caicos Islands|TC
Tuvalu|TV
Türkiye|TR
Uganda|UG
Ukraine|UA
United Arab Emirates|AE
United Kingdom|GB
United States|US
United States Minor Outlying Islands|UM
Uruguay|UY
Uzbekistan|UZ
Vanuatu|VU
Venezuela, Bolivarian Republic of|VE
Viet Nam|VN
Virgin Islands, British|VG
Virgin Islands, U.S.|VI
Wallis and Futuna|WF
Western Sahara|EH
Yemen|YE
Zambia|ZM
Zimbabwe|ZW
Åland Islands|AX"""

# Published 2026 household benchmark values, USD/kWh. Missing codes stay blank.
_PRICE_ROWS = """AF|0.052
AL|0.119
DZ|0.041
AD|0.196
AO|0.016
AR|0.092
AM|0.113
AW|0.210
AU|0.259
AT|0.356
AZ|0.048
BS|0.346
BH|0.048
BD|0.063
BB|0.315
BY|0.088
BE|0.409
BZ|0.220
BM|0.464
BT|0.015
BW|0.094
BR|0.166
BF|0.209
BG|0.157
KH|0.150
CM|0.085
CA|0.123
KY|0.416
LI|0.397
CV|0.330
CL|0.231
CN|0.076
CO|0.212
CR|0.171
HR|0.183
CU|0.014
CY|0.348
CZ|0.350
CI|0.132
DK|0.352
EC|0.097
EG|0.023
SV|0.255
EE|0.294
SZ|0.132
ET|0.006
FI|0.177
FR|0.276
GA|0.208
GE|0.069
DE|0.409
GH|0.151
GR|0.257
GT|0.301
HN|0.232
HK|0.184
HU|0.112
IS|0.181
IN|0.076
ID|0.090
IQ|0.015
IE|0.453
IL|0.188
IT|0.415
JM|0.290
JP|0.227
JO|0.090
KZ|0.058
KE|0.218
KR|0.126
KW|0.040
KG|0.015
LA|0.035
LV|0.279
LS|0.109
LT|0.288
LU|0.260
MG|0.130
MW|0.089
MY|0.049
MV|0.103
ML|0.224
MT|0.149
MU|0.136
MX|0.110
MD|0.181
ME|0.120
MA|0.121
MZ|0.127
MM|0.025
NA|0.145
NP|0.042
NL|0.287
NZ|0.213
NI|0.176
NG|0.036
NO|0.169
OM|0.031
PK|0.063
PA|0.177
PY|0.056
PE|0.187
PH|0.211
PL|0.236
PT|0.240
QA|0.032
RO|0.233
RU|0.070
RW|0.213
SA|0.052
SN|0.183
RS|0.131
SL|0.234
SG|0.236
SK|0.216
SI|0.229
ZA|0.215
ES|0.259
LK|0.112
SD|0.019
SR|0.051
SE|0.247
CH|0.367
TW|0.099
TZ|0.090
TH|0.125
TG|0.200
TT|0.057
TN|0.067
TR|0.067
UG|0.171
UA|0.085
AE|0.080
GB|0.405
US|0.190
UY|0.255
UZ|0.040
VE|0.069
VN|0.078
ZM|0.024
CD|0.066
"""

@dataclass(frozen=True)
class CountryElectricityRate:
    country_code: str
    country_name: str
    price_per_kwh: float | None
    currency_code: str = "USD"
    rate_kind: str = "household_reference"
    data_year: int | None = 2026
    source: str | None = ELECTRICITY_DATA_SOURCE
    source_url: str | None = ELECTRICITY_DATA_SOURCE_URL
    is_user_override: bool = False

    @property
    def requires_manual_rate(self) -> bool:
        return self.price_per_kwh is None

    def to_dict(self) -> dict[str, object]:
        return {
            "country_code": self.country_code, "country_name": self.country_name,
            "price_per_kwh": self.price_per_kwh, "currency_code": self.currency_code,
            "rate_kind": self.rate_kind, "data_year": self.data_year,
            "source": self.source, "source_url": self.source_url,
            "is_user_override": self.is_user_override,
            "requires_manual_rate": self.requires_manual_rate,
        }


def _validate_price(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("electricity price must be a number.")
    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError("electricity price must be finite and non-negative.") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError("electricity price must be finite and non-negative.")
    return number


_COUNTRIES = tuple(
    (line.rsplit("|", 1)[0], line.rsplit("|", 1)[1].upper())
    for line in _COUNTRY_ROWS.splitlines() if line.strip()
)
_COUNTRY_NAMES = {code: name for name, code in _COUNTRIES}
_PRICES = {code: float(price) for code, price in (
    line.split("|", 1) for line in _PRICE_ROWS.splitlines() if line.strip()
)}
if len(_COUNTRIES) != 249 or len(_COUNTRY_NAMES) != 249:
    raise RuntimeError("Expected 249 unique ISO country/territory codes.")
if not set(_PRICES).issubset(_COUNTRY_NAMES):
    raise RuntimeError("Electricity reference contains an unknown country code.")


def list_country_electricity_rates(*, query: str = "", limit: int | None = None) -> tuple[CountryElectricityRate, ...]:
    """List all 249 ISO entities; countries without a known tariff have None."""
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ValueError("limit must be a positive integer or None.")
    if not isinstance(query, str):
        raise ValueError("query must be a string.")
    needle = re.sub(r"\s+", " ", query).strip().casefold()
    if len(needle) == 2:
        exact_code = needle.upper()
        if exact_code in _COUNTRY_NAMES:
            name = _COUNTRY_NAMES[exact_code]
            return (CountryElectricityRate(exact_code, name, _PRICES.get(exact_code)),)
    rows = [
        CountryElectricityRate(code, name, _PRICES.get(code))
        for name, code in _COUNTRIES
        if not needle or needle in name.casefold() or needle in code.casefold()
    ]
    return tuple(rows[:limit] if limit is not None else rows)


def get_country_electricity_rate(
    country_code: str, *, override_price_per_kwh: float | None = None,
    override_currency_code: str = "USD",
) -> CountryElectricityRate:
    """Get a country reference or replace it with an explicitly entered tariff."""
    if not isinstance(country_code, str) or len(country_code.strip()) != 2:
        raise ValueError("country_code must be a two-letter ISO alpha-2 code.")
    code = country_code.strip().upper()
    if code not in _COUNTRY_NAMES:
        raise ValueError(f"Unknown ISO country code: {code}.")
    if override_price_per_kwh is not None:
        price = _validate_price(override_price_per_kwh)
        if not isinstance(override_currency_code, str) or not re.fullmatch(r"[A-Za-z]{3}", override_currency_code.strip()):
            raise ValueError("override_currency_code must be a three-letter code.")
        return CountryElectricityRate(
            code, _COUNTRY_NAMES[code], price, override_currency_code.strip().upper(),
            "user_entered", None, None, None, True,
        )
    return CountryElectricityRate(code, _COUNTRY_NAMES[code], _PRICES.get(code))


def countries_requiring_manual_electricity_rate() -> tuple[CountryElectricityRate, ...]:
    """Return every country/territory without a published reference rate."""
    return tuple(row for row in list_country_electricity_rates() if row.requires_manual_rate)
