# Bosch2Lox - návod česky

Plugin pro LoxBerry, který po místní síti propojí tepelné čerpadlo Bosch (přes jeho IP modul) s Loxone
Miniserverem. Bez cloudu a bez účtu Bosch.

Umí:

- přepnout čerpadlo na **vytápění**, **chlazení**, **trvalé léto** nebo **automatiku**,
- předat do Loxone teploty, žádané hodnoty, výkon kompresoru a stav teplé vody,
- spustit **jednorázový ohřev teplé vody**,
- hlásit do Loxone **poruchy a požadavky údržby**,
- číst nebo zapsat jakoukoli další hodnotu, kterou modul zpřístupní.

Ověřeno na Bosch Compress 7000i AW s IP modulem (firmware 04.08.02). Stejný protokol používají Buderus KM200 /
KM100 / KM50, „IP inside“ a Junkers MB LAN 2 - ty by měly fungovat také, ale vyzkoušené nejsou.

Projekt není spojen se společností Bosch ani jí není podporován.

## Co budete potřebovat

- LoxBerry 3.0 nebo novější,
- IP modul čerpadla ve stejné síti, ideálně s pevnou IP adresou (rezervace v routeru),
- **heslo ze štítku** IP modulu (čtyři skupiny znaků).

## Instalace

1. LoxBerry -> **Plugin Management** -> nainstalujte ZIP z
   [poslední verze](https://github.com/mi3k8y/bosch2lox/releases/latest).
2. Otevřete plugin. Nahoře je **Průvodce nastavením** se čtyřmi kroky, které se postupně odškrtávají.

## 1. Připojení

Vyplňte IP adresu modulu, heslo ze štítku a osobní heslo, klikněte na **Uložit** a **Test připojení**.

**Osobní heslo** je heslo, které se do modulu ukládá při prvním spárování. Pokud jste modul párovali jen přes
aplikaci s účtem Bosch ID (např. HomeCom Easy), žádné osobní heslo v modulu není. Poznáte to tak, že test
napíše „Key works only with an EMPTY private password“. V tom případě:

1. pod výsledkem testu se objeví pole **nové osobní heslo**,
2. zadejte heslo o 8-32 znacích, jen písmena a číslice,
3. klikněte na **Nastavit v modulu**.

Plugin heslo zapíše do modulu, uloží si ho a test zopakuje. Tlačítkem s okem si uložená hesla zobrazíte.

## 2. Průzkum zařízení

**Spustit průzkum** projde všechna data modulu (1-5 minut). U každé hodnoty je česky napsáno, co znamená,
aktuální hodnota a povolený rozsah. Zeleně jsou hodnoty, které lze zapisovat. Výsledek lze filtrovat a stáhnout
jako JSON (hesla neobsahuje).

Popisy vycházejí z názvů hodnot a zkušeností komunity, nejsou z dokumentace výrobce. Hodnoty, které modul po
místní síti nevydá (HTTP 403), se nezobrazují.

## 3. Režimy

Klikněte na **Navrhnout režimy z průzkumu**. Plugin najde přepínač režimu a předvyplní:

| Režim | Číslo `mode_num` | Co čerpadlo dělá |
|---|---|---|
| Vytápění | 1 | trvale topí |
| Chlazení | 2 | trvale chladí |
| Trvalé léto | 3 | topení i chlazení vypnuto, teplá voda běží dál |
| Automaticky | - | čerpadlo přepíná samo podle venkovní teploty; `mode_num` ukazuje, co skutečně dělá |

Zkontrolujte a klikněte na **Uložit režimy, hodnoty a nastavení**. Tlačítka režimů nahoře na stránce pak
čerpadlo opravdu přepínají (po potvrzení).

## 4. Napojení na Loxone

V pluginu je oddíl **Napojení na Loxone** s postupem a dvěma šablonami:

**Příkazy (virtuální výstup)**

1. Stáhněte `VO_Bosch2Lox.xml`.
2. V Loxone Configu označte *Virtuální výstupy*, zvolte *Předdefinovaná zařízení -> Importovat šablonu* a
   vyberte soubor. Pak šablonu vložte.
3. Vznikne výstup s příkazem pro každý režim a pro teplou vodu (podle toho, co čerpadlo nabízí):
   - jednorázový ohřev start / stop,
   - režim teplé vody Vypnuto / Komfort / Eco / Eco+ / Vlastní program,
   - analogové příkazy: teplota a délka jednorázového ohřevu a teploty režimů Komfort, Eco a Eco+.

   Digitální příkaz se odešle při náběžné hraně na vstupu. Analogový příkaz obsahuje `<v>` a Loxone ho pošle
   při každé změně hodnoty na vstupu. Plugin hodnotu před zápisem ořízne na rozsah, který čerpadlo povoluje
   (např. jednorázový ohřev 50–70 °C), a zaokrouhlí na 0,5. Neplatný text a hodnotu jen ke čtení odmítne.

**Stav (virtuální HTTP vstup)**

1. Stáhněte `VI_Bosch2Lox.xml` a importujte stejně pod *Virtuální vstupy*.
2. Vzniknou vstupy:

| Vstup | Význam |
|---|---|
| `mode_num` | 1 vytápění, 2 chlazení, 3 trvalé léto, 0 neznámý |
| `online` | 1 = modul odpovídá |
| `auth` | 1 = přihlášení funguje |
| `fault` | 0 v pořádku, 1 údržba / hlášení, 2 porucha |
| `fault_code` | číselný kód první poruchy |
| `fault_text` | jen text (není v šabloně vstupu): kód a český název první poruchy, např. `A01-5246 Poplach Z1: …`; bez poruchy `-` |
| další | sledované hodnoty, které si v pluginu zvolíte |

Textové hodnoty (např. `stop` / `start`) chodí do Loxone jako čísla 0, 1, 2 ... podle pořadí v seznamu
povolených hodnot; legenda je v pluginu.

Teplá voda (návrh pluginu z průzkumu):

| Vstup | Význam |
|---|---|
| `dhw_mode` | režim TV: 0 Vypnuto, 1 Komfort (`low`), 2 Eco (`high`), 3 vlastní program, 4 Eco+ (`eco`) |
| `dhw_charge_setpoint` | teplota jednorázového ohřevu (°C) |
| `dhw_charge_duration` | délka jednorázového ohřevu (min) |
| `dhw_level_low` / `dhw_level_high` / `dhw_level_eco` | žádaná teplota v režimu Komfort / Eco / Eco+ (°C) |

Názvy Komfort / Eco / Eco+ odpovídají displeji regulace HPC 400. Pořadí čísel se může u jiných regulací lišit,
proto platí legenda v pluginu.

**Doporučení pro logiku v Loxone**

- Příkaz režimu posílejte jen tehdy, když se požadovaný režim liší od `mode_num`.
- Změnu režimu zpozděte o minutu až dvě, ať se kompresor nepřepíná sem a tam.
- Chlazení blokujte, když je venku zima.
- Notifikaci poruchy uděláte blokem „Větší než 0“ na vstupu `fault` s vyplněnou zprávou při zapnutí.

### Význam poruch a text poruchy v Loxone

- V části **Stav** plugin u každé poruchy ukáže kód na displeji (např. `A01`), číselný kód příčiny (např. `5246`),
  český název, anglický originál, popis, kdo ji může řešit (uživatel / servis) a seznam možných příčin s postupem.
- Pole **Vyhledat kód poruchy** ukáže totéž pro libovolný kód.
- Tabulka má 163 kódů tepelných čerpadel a pochází z komunitního projektu bosch-thermostat-client. Není to oficiální
  dokumentace výrobce – rozhodující je návod k čerpadlu a servis. Neznámý kód se zobrazí jen jako číslo.
- **Text do Loxone:** virtuální HTTP vstup umí jen čísla, proto plugin text posílá sám. V Loxone Configu vytvořte
  *virtuální textový vstup*, v **Nastavení** pluginu zapněte „Text poruchy do Loxone“, vyberte Miniserver a zadejte
  UUID vstupu (nebo název bez mezer a lomítek). Plugin pošle např. `A01-5246 Poplach Z1: …`, bez poruchy `-`.
  Přihlášení k Miniserveru si bere z nastavení LoxBerry; nikam ho nezapisuje.

## Sledované hodnoty

V oddílu **Sledované hodnoty** je jeden řádek na hodnotu ve tvaru `id = /cesta`, například:

```
outdoor_temp = /system/sensors/temperatures/outdoor_t1
return_temp  = /system/sensors/temperatures/return
modulation   = /heatSources/actualModulation
```

Cestu vyberte v průzkumu. Id je název hodnoty v Loxone.

## Když něco nefunguje

| Projev | Řešení |
|---|---|
| Odpovídá jen `/gateway/uuid`, vše ostatní 403 | v modulu není osobní heslo - viz krok 1 |
| „wrong gateway or private password“ | zkontrolujte obě hesla (tlačítko s okem); heslo ze štítku rozlišuje velká a malá písmena |
| Zápis vrací chybu 502 | hodnota není zapisovatelná nebo není v povoleném rozsahu |
| `mode_num` je stále 0 | režimy nemají vyplněné „Rozpoznání“ |
| Služba neběží | **Restart služby** v pluginu, log je dole na stránce |

## Bezpečnost

Hesla jsou uložena jen na LoxBerry (soubor s právy 600), nezapisují se do logu a po síti je plugin nevydá.
API na portu 8078 je ve výchozím stavu bez ověření - kdokoli ve vaší síti může čerpadlo přepnout. Pokud to
vadí, nastavte v pluginu **API klíč**.

## Omezení

Přepnutí na chlazení, trvalé léto a automatiku, jednorázový ohřev a hlášení poruch jsou ověřené jen proti
simulovanému modulu. Na skutečném čerpadle byl ověřen zápis režimu, který už byl aktivní. Spotřebu energie
modul po místní síti spolehlivě neposkytuje.

Úplný popis API a seznam užitečných hodnot je v [README](../README.md).
