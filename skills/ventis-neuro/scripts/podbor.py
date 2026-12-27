#!/usr/bin/env python3
"""Вентис_нейро: предварительный подбор системы VentyFlex Ø75.

Запуск:  python3 podbor.py dom.json              отчет Markdown, цены с ventys.ru
         python3 podbor.py dom.json --bez-seti   цены из assets/katalog.json
         python3 podbor.py dom.json --json       те же данные в JSON
Формат входного файла: references/vhodnye-dannye.md. Нужен только Python 3.8+.
Скрипт ничего не отправляет: единственный запрос — загрузка открытого прайса ventys.ru/yml.xml.
"""
import argparse, json, math, os, sys, urllib.request
import xml.etree.ElementTree as ET

BAZA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NA_TRUBU = 30            # м³/ч, предел одной трубы R-75
BUHTA = 50               # м
ZAPAS = 1.10             # запас длины и колец
SHAG_KLIPS = 1.5         # м, инструкция R-75: 1,5–2 м
TRASSA_PO_UMOLCH = 12    # м, если длина не задана
VYVODY = (6, 10, 15, 18)
MAGISTRAL = {6: 125, 10: 160, 15: 200, 18: 200}
# потери коробки, Па = A + K·Q² (приток, вытяжка); расчетные значения с карточек ventys.ru
POTERI = {6: ((4.00, 3.372e-4), (4.38, 3.723e-4)), 10: ((3.99, 2.045e-4), (4.40, 2.249e-4)),
          15: ((4.00, 1.379e-4), (4.38, 1.517e-4)), 18: ((4.00, 1.379e-4), (4.38, 1.517e-4))}

ZHILYE = {"спальня", "детская", "гостиная", "кабинет", "столовая", "игровая", "жилая"}
KUHNI = {"кухня", "кухня-гостиная", "кухня-столовая"}
VLAZHNYE = {"ванная": 50, "душевая": 50, "санузел": 50, "туалет": 25, "постирочная": 25}
KLADOVYE = {"гардеробная", "кладовая"}
BEZ_TOCHEK = {"коридор", "холл", "прихожая", "лестница", "тамбур"}
OTDELNO = {"котельная": "вентиляция по типу котла", "гараж": "только отдельная система",
           "сауна": "отдельный расчет", "баня": "отдельный расчет", "бассейн": "отдельный расчет с осушением",
           "мастерская": "отдельный расчет"}
VSE_TIPY = ZHILYE | KUHNI | set(VLAZHNYE) | KLADOVYE | BEZ_TOCHEK | set(OTDELNO)


class Oshibka(Exception):
    pass


def chislo(v, gde, minimum=0.0, strogo=True):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Oshibka(f"{gde}: нужно число, получено {v!r}")
    if v < minimum or (strogo and v == minimum):
        raise Oshibka(f"{gde}: значение {v} не подходит")
    return float(v)


def zagruzit_ceny(bez_seti):
    with open(os.path.join(BAZA, "assets", "katalog.json"), encoding="utf-8") as f:
        kat = json.load(f)
    tov = kat["tovary"]
    snimok = f"сохраненные цены от {kat['data_cen']}, перед заказом проверьте на ventys.ru"
    if bez_seti:
        return tov, snimok
    try:
        z = urllib.request.Request(kat["istochnik_cen"], headers={"User-Agent": "ventis-neuro/1.0"})
        with urllib.request.urlopen(z, timeout=15) as r:
            koren = ET.fromstring(r.read(3_000_000))
        na_sajte = {}
        for o in koren.iter("offer"):
            na_sajte[(o.findtext("url") or "").rstrip("/")] = (float(o.findtext("price")), o.get("available") != "false")
        if not na_sajte:
            raise ValueError("пустой прайс")
    except Exception as e:                       # нет сети, запрет песочницы, ошибка сайта
        return tov, snimok + f" (сайт недоступен: {type(e).__name__})"
    for kod, t in tov.items():
        c = na_sajte.get(t["url"].rstrip("/"))
        if c is None:
            t["net"] = True
        else:
            t["cena"] = c[0]
            t["net"] = not c[1]
    return tov, "текущие цены ventys.ru"


def vozduh(d):
    """Приток и вытяжка по помещениям. Нормы: references/normy.md"""
    dom = d.get("tip_zdaniya", "дом")
    if dom not in ("дом", "квартира"):
        raise Oshibka("tip_zdaniya: «дом» или «квартира»")
    plita = d.get("plita")
    if plita not in ("электрическая", "газовая"):
        raise Oshibka("plita: «электрическая» или «газовая»")
    kuh = 100 if plita == "газовая" else 60
    rooms, vne, pred = [], [], []
    spisok = d.get("pomeshcheniya")
    if not isinstance(spisok, list) or not spisok:
        raise Oshibka("pomeshcheniya: нужен непустой список")
    obem_vsego = pl_vsego = pl_zhil = 0.0
    for i, r in enumerate(spisok, 1):
        tip = str(r.get("tip", "")).lower()
        n = str(r.get("nazvanie") or f"{tip.capitalize() or 'Помещение'} ({i})")
        if tip not in VSE_TIPY:
            raise Oshibka(f"{n}: неизвестный тип «{tip}». Есть: {', '.join(sorted(VSE_TIPY))}")
        zadano = "pritok" in r or "vytyazhka" in r
        if zadano:                              # расходы из проекта: площадь и высота не нужны
            pl = chislo(r.get("ploshchad", 0), f"{n}, ploshchad", strogo=False)
            h = chislo(r.get("vysota", d.get("vysota", 0)), f"{n}, vysota", strogo=False)
        else:
            pl = chislo(r.get("ploshchad"), f"{n}, ploshchad")
            h = chislo(r.get("vysota", d.get("vysota")), f"{n}, vysota")
        if h and not 2 <= h <= 8:
            pred.append(f"{n}: необычная высота {h} м, проверьте")
        if tip in OTDELNO:
            vne.append(f"{n}: {OTDELNO[tip]}")
            continue
        V = pl * h
        obem_vsego += V
        pl_vsego += pl
        zh = tip in ZHILYE or tip in ("кухня-гостиная", "кухня-столовая")
        if zh:
            pl_zhil += pl
        lyudi = chislo(r.get("lyudi", 0), f"{n}, lyudi", strogo=False)
        p = v = 0.0
        osn = []
        if zh:
            p = 30 * lyudi
            if lyudi:
                osn.append("30 м³/ч на человека")
            if dom == "дом" and V > p:
                p, osn = V, ["1 обмен в час"]
        if tip in KUHNI:
            v = kuh
            osn.append(f"кухня {kuh}")
        elif tip in VLAZHNYE:
            v = VLAZHNYE[tip]
            osn.append(f"норма {v}")
        elif tip in KLADOVYE:
            v = 0.2 * V
            osn.append("0,2 обмена в час")
        if zadano:
            p = chislo(r.get("pritok", 0), f"{n}, pritok", strogo=False)
            v = chislo(r.get("vytyazhka", 0), f"{n}, vytyazhka", strogo=False)
            osn = ["из проекта"]
        rooms.append(dict(n=n, tip=tip, et=r.get("etazh", 1), pl=pl, h=h, p=p, v=v, osn=", ".join(osn), zh=zh, lyudi=lyudi,
                          tr=r.get("trassa_m"), ust=r.get("ustanovka", "потолок"), zadano=zadano))
    if not rooms:
        raise Oshibka("нет помещений, которые обслуживает система")
    iz_proekta = any(r["zadano"] for r in rooms)
    if iz_proekta and not all(r["zadano"] or r["tip"] in BEZ_TOCHEK for r in rooms):
        raise Oshibka("расходы заданы не для всех помещений: укажите pritok и vytyazhka у каждого (0, если точки нет) или уберите везде")
    lyudi = d.get("lyudi")
    P, W = sum(r["p"] for r in rooms), sum(r["v"] for r in rooms)
    if not iz_proekta:
        zh = [r for r in rooms if r["zh"]]
        if not zh:
            raise Oshibka("нет ни одной жилой комнаты для притока")
        lyudi = chislo(lyudi, "lyudi (сколько человек живет)")
        minimum = 30 * lyudi
        if dom == "квартира":
            minimum = 3 * pl_zhil if pl_vsego / lyudi < 20 else max(minimum, 0.35 * obem_vsego)
        # поднимаем приток до минимума на людей и до суммы вытяжки
        cel = max(P, minimum, W)
        if cel > P + 1e-9:
            dob = cel - P
            for r in zh:
                r["p"] += dob * r["pl"] / pl_zhil
                r["osn"] += ("; " if r["osn"] else "") + "увеличен для баланса"
            P = cel
        # лишний приток забираем из кухни, ванных и санузлов; туалет, постирочная и кладовые остаются на норме
        if P > W + 1e-9:
            vyt = [r for r in rooms if r["v"] > 0]
            if not vyt:
                raise Oshibka("нет помещений для вытяжки: добавьте кухню, санузел или ванную")
            krup = [r for r in vyt if r["v"] >= 50 and r["tip"] not in KLADOVYE] or vyt
            dob, baza = P - W, sum(r["v"] for r in krup)
            for r in krup:
                r["v"] += dob * r["v"] / baza
                r["osn"] += "; вытяжка увеличена для баланса"
        # округляем до 5 м³/ч и убираем остаток из самой большой точки
        for r in rooms:
            r["p"], r["v"] = (math.ceil(round(r[x] / 5, 6)) * 5 for x in ("p", "v"))
        P, W = sum(r["p"] for r in rooms), sum(r["v"] for r in rooms)
        if P != W:
            x = "v" if P > W else "p"
            b = max(rooms, key=lambda r: r[x])
            b[x] += abs(P - W)
            if "баланса" not in b["osn"]:
                b["osn"] += "; увеличен для баланса"
        spal = [r for r in zh if r["tip"] in ("спальня", "детская")]
        if spal and sum(r["lyudi"] for r in spal) < lyudi:
            pred.append("в спальнях и детских указано меньше людей, чем живет: распределите их по комнатам, расход может вырасти")
        P = W = max(P, W)
    elif abs(P - W) > 0.5:
        pred.append(f"в проекте приток {P:.0f} и вытяжка {W:.0f} м³/ч не равны: уточните у проектировщика")
    if dom == "квартира":
        pred.append("в квартире воздух из кухни и санузлов часто удаляют в общедомовые каналы: схему вытяжки и выброс согласуйте по проекту и правилам дома")
    return rooms, vne, pred, P, W


def korobki(n):
    """Меньше коробок, затем меньше лишних выводов."""
    luch = {0: ()}
    for k in range(1, n + 1):
        var = [luch[max(0, k - v)] + (v,) for v in VYVODY]
        luch[k] = min(var, key=lambda c: (len(c), sum(c)))
    return sorted(luch[n], reverse=True)


def raskroj(kuski):
    """Сколько бухт нужно без стыков; труба длиннее 50 м стыкуется муфтой."""
    muft, melk = 0, []
    for l in kuski:
        while l > BUHTA + 1e-9:
            melk.append(BUHTA)
            muft += 1
            l -= BUHTA
        melk.append(l)
    ost = []
    for l in sorted(melk, reverse=True):
        for i, o in enumerate(ost):
            if o >= l - 1e-9:
                ost[i] -= l
                break
        else:
            ost.append(BUHTA - l)
    return len(ost), muft


def podbor(d, tov, dlina=TRASSA_PO_UMOLCH):
    rooms, vne, pred, P, W = vozduh(d)
    reg = d.get("regulirovka", True)
    otvody = int(chislo(d.get("otvody_90", 0), "otvody_90", strogo=False))
    kol, tochki, kuski, vetki, gruppy = {}, [], [], [], {}
    bez_dliny = []

    def add(k, n):
        if n:
            kol[k] = kol.get(k, 0) + n

    for r in rooms:
        for sis, q in (("приток", r["p"]), ("вытяжка", r["v"])):
            if q <= 0:
                continue
            trub = math.ceil(q / NA_TRUBU - 1e-9)
            if r["ust"] == "пол":
                if sis == "вытяжка" and r["p"] <= 0:
                    pred.append(f"{r['n']}: вытяжка через пол не рекомендуется, посчитали потолочную коробку")
            if r["ust"] == "пол" and sis == "приток":
                trub += trub % 2                # на каждый пленум по 2 трубы, иначе воздух разойдется неровно
                izd = {"RPF": math.ceil(trub / 2)}
            elif r["ust"] in ("потолок", "стена", "пол"):
                izd = {"DWK-3": 1} if trub == 3 else {"OWK-2": math.ceil(trub / 2)}
                if trub == 3:
                    add("TLH-75", 1)            # третий вывод DWK-3 закрыт заглушкой
            else:
                raise Oshibka(f"{r['n']}: ustanovka — «потолок», «стена» или «пол»")
            for k, n in izd.items():
                add(k, n)
            l = r["tr"]
            if l is None:
                l = dlina
                if r["n"] not in bez_dliny:
                    bez_dliny.append(r["n"])
            l = chislo(l, f"{r['n']}, trassa_m")
            kuski += [l * ZAPAS] * trub
            gruppy.setdefault((str(r["et"]), sis), [0, 0.0])
            gruppy[(str(r["et"]), sis)][0] += trub
            gruppy[(str(r["et"]), sis)][1] += q
            tochki.append(dict(pomeshchenie=r["n"], etazh=r["et"], sistema=sis, rashod=round(q), trub=trub,
                               na_trubu=round(q / trub, 1), izdelie=izd))
            vetki.append((str(r["et"]), sis, r["n"], q / trub, l, "RPF" in izd))
    if not tochki:
        raise Oshibka("нет ни одной точки с расходом")
    koll = []
    for (et, sis), (n, q) in sorted(gruppy.items()):
        for v in korobki(n):
            koll.append(dict(etazh=et, sistema=sis, kod=("pVK-" if reg else "VK-") + str(v), vyvodov=v, magistral=MAGISTRAL[v]))
            add(koll[-1]["kod"], 1)
        ks = [k for k in koll if (k["etazh"], k["sistema"]) == (et, sis)]
        lishn = sum(k["vyvodov"] for k in ks) - n
        ks[-1]["svobodno"] = lishn
        for k in ks:
            k["rashod"] = round(q * k["vyvodov"] / sum(x["vyvodov"] for x in ks))
        # вариант: меньшая коробка и пробивные боковые выводы
        if len(ks) == 1:
            for v in VYVODY:
                if v < ks[0]["vyvodov"] and v < n <= v + 4 and q <= v * NA_TRUBU:
                    dop = n - v
                    kl = "TH-75" if reg else "TLH-75"
                    alt = tov[ks[0]["kod"].split("-")[0] + f"-{v}"]["cena"] + dop * tov[kl]["cena"]
                    if alt < tov[ks[0]["kod"]]["cena"]:
                        pred.append(f"этаж {et}, {sis}: вместо {ks[0]['kod']} можно взять {ks[0]['kod'].split('-')[0]}-{v} и {dop} × {kl} в боковые "
                                    f"выводы, магистраль Ø{MAGISTRAL[v]}, дешевле на {r_(tov[ks[0]['kod']]['cena'] - alt)} ₽. Запаса выводов почти не останется")
                    break
        if lishn and not reg:
            pred.append(f"этаж {et}, {sis}: {lishn} свободн. вывод(а) VK закройте заглушками, их нет в каталоге VentyFlex")
    trub = len(kuski)
    buht, muft = raskroj(kuski)
    add("R-75", buht)
    add("VM-75", muft)
    add("BB-75", otvody)
    kolec = 2 * trub + 2 * muft + 2 * otvody
    add("DR-75", math.ceil(kolec * ZAPAS / 10 - 1e-9))
    metrov = sum(kuski)
    if d.get("klipsy", True):
        add("PC-75", math.ceil(metrov / SHAG_KLIPS / 25))
    # известные потери самой нагруженной ветки
    hud = {}
    for et, sis, n, q1, l, rpf in vetki:
        i = 0 if sis == "приток" else 1
        dp = 0.00484 * q1 ** 1.871 * l + (0.9 * (q1 / 30) ** 2 if reg else 0)
        dp += max(POTERI[k["vyvodov"]][i][0] + POTERI[k["vyvodov"]][i][1] * k["rashod"] ** 2
                  for k in koll if (k["etazh"], k["sistema"]) == (et, sis))
        if rpf:
            dp += 7.5 * (q1 / 30) ** 2
        if dp > hud.get(sis, (0, ""))[0]:
            hud[sis] = (dp, n)
    poz, itog = [], 0
    poryadok = list(tov)
    for k in sorted(kol, key=poryadok.index):
        t = tov[k]
        s = kol[k] * t["cena"]
        itog += s
        poz.append(dict(kod=k, art=t["art"], nazvanie=t["nazvanie"], kol=kol[k], cena=t["cena"], summa=s, url=t["url"]))
        if t.get("net"):
            pred.append(f"{k}: сейчас нет в прайсе или в наличии на сайте, уточните у Вентис")
    if bez_dliny:
        pred.append(f"длина трассы не задана, принято {dlina} м: " + ", ".join(bez_dliny))
        if dlina == TRASSA_PO_UMOLCH:
            a, b = (podbor(d, tov, x)["itogo"] for x in (8, 16))
            pred.append(f"от длины сильно зависит цена: при 8 м комплект стоит {r_(a)} ₽, при 16 м {r_(b)} ₽")
    if "RPF" in kol:
        pred.append("пленум RPF высотой 300 мм: до заливки проверьте, поместится ли он в пол. Если нет, подавайте воздух из потолка или стены")
    if d.get("plita") == "газовая":
        pred.append("газовая плита: вытяжке над плитой нужен свой канал и приток на замену удаляемому воздуху, проверьте с проектировщиком")
    if any(t["rashod"] <= 10 for t in tochki):
        pred.append("точки до 10 м³/ч (обычно гардеробная) иногда заменяют перетоком через дверь: решает проектировщик")
    minb = math.ceil(metrov / BUHTA)
    if buht > minb:
        pred.append(f"R-75 посчитан без стыков: {buht} бухт. Если соединять остатки муфтами VM-75 и кольцами, может хватить {minb}")
    dif = sum(sum(t["izdelie"].values()) for t in tochki if "RPF" not in t["izdelie"])
    resh = sum(t["izdelie"].get("RPF", 0) for t in tochki)
    return dict(obekt=d.get("obekt", "Объект"), pritok=round(P), vytyazhka=round(W), rooms=rooms, tochki=tochki, kollektory=koll,
                trub=trub, metrov=round(metrov), kolec=kolec, spec=poz, itogo=itog, poteri=hud, vne=vne,
                preduprezhdeniya=pred, diffuzory=dif, reshetki=resh,
                zaglushki=sum(t["trub"] % 2 for t in tochki if "OWK-2" in t["izdelie"]))


def r_(x):
    return f"{x:,.0f}".replace(",", " ")


def otchet(z, istok):
    o = [f"# Подбор VentyFlex: {z['obekt']}", "",
         "Предварительный расчет. Перед заказом его проверяет инженер по планам.", "",
         f"**Приток {z['pritok']} м³/ч, вытяжка {z['vytyazhka']} м³/ч. Комплект VentyFlex: {r_(z['itogo'])} ₽** ({istok}).", "",
         "## Воздух по помещениям", "",
         "| Этаж | Помещение | Площадь, м² | Приток, м³/ч | Вытяжка, м³/ч | Основание |", "|---|---|---|---|---|---|"]
    o += [f"| {x['et']} | {x['n']} | {format(x['pl'], 'g') if x['pl'] else '—'} | {x['p']:.0f} | {x['v']:.0f} | {x['osn'] or 'переток через двери'} |" for x in z["rooms"]]
    o += ["", "## Точки", "", "| Этаж | Помещение | Система | Расход, м³/ч | Труб R-75 | На трубу, м³/ч | Изделие |", "|---|---|---|---|---|---|---|"]
    o += [f"| {t['etazh']} | {t['pomeshchenie']} | {t['sistema']} | {t['rashod']} | {t['trub']} | {t['na_trubu']:g} | "
          + ", ".join(f"{k} × {n}" for k, n in t["izdelie"].items()) + " |" for t in z["tochki"]]
    o += ["", "## Коллекторы", "", "| Этаж | Система | Коробка | Магистраль | Расход, м³/ч | Свободных выводов |", "|---|---|---|---|---|---|"]
    o += [f"| {k['etazh']} | {k['sistema']} | {k['kod']} | Ø{k['magistral']} | {k['rashod']} | {k.get('svobodno', 0)} |" for k in z["kollektory"]]
    o += ["", "## Спецификация VentyFlex", "", "| Артикул | Товар | Кол-во | Цена, ₽ | Сумма, ₽ |", "|---|---|---|---|---|"]
    o += [f"| {p['art'] or '—'} | [{p['nazvanie']}]({p['url']}) | {p['kol']} | {r_(p['cena'])} | {r_(p['summa'])} |" for p in z["spec"]]
    o += [f"| | **Итого** | | | **{r_(z['itogo'])}** |", "",
          f"Труб {z['trub']}, всего {z['metrov']} м с запасом 10%. Колец нужно {z['kolec']}, комплекты посчитаны с запасом 10%.", "",
          "## Не входит в комплект", "",
          f"- вентустановка на {max(z['pritok'], z['vytyazhka'])} м³/ч, с запасом по напору;"]
    if z["diffuzory"]:
        o.append(f"- клапаны (диффузоры) Ø125: {z['diffuzory']} шт.;")
    if z["zaglushki"]:
        o.append(f"- заглушки на свободный вывод OWK-2: {z['zaglushki']} шт.;")
    if z["reshetki"]:
        o.append(f"- напольные решетки 300×100: {z['reshetki']} шт.;")
    o += ["- магистрали от установки до коллекторов с утеплением, шумоглушители, забор и выброс;", "- монтаж, автоматика, доставка.", "",
          "## Потери давления", ""]
    o += [f"- {s}: {dp:.0f} Па на ветке «{n}»;" for s, (dp, n) in z["poteri"].items()]
    o.append("- учтены коллектор, прямая труба R-75, открытый клапан и пленум RPF. Повороты, коробки OWK-2 и DWK-3, диффузоры, магистраль, "
             "шумоглушители и фильтры добавляет проектировщик.")
    if z["vne"]:
        o += ["", "## Считать отдельно", ""] + [f"- {x}" for x in z["vne"]]
    if z["preduprezhdeniya"]:
        o += ["", "## Проверьте", ""] + [f"- {x}" for x in z["preduprezhdeniya"]]
    o += ["", "Заказ и проверка инженером: https://ventys.ru/raschet-proekta/, info@ventys.ru, +7 (495) 191-90-45"]
    return "\n".join(o)


def main():
    a = argparse.ArgumentParser(description="Предварительный подбор VentyFlex")
    a.add_argument("fajl", help="JSON с помещениями, «-» — из stdin")
    a.add_argument("--bez-seti", action="store_true")
    a.add_argument("--json", action="store_true")
    a = a.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        if a.fajl == "-":
            d = json.load(sys.stdin)
        else:
            with open(a.fajl, encoding="utf-8-sig") as f:
                d = json.load(f)
        if not isinstance(d, dict):
            raise Oshibka("в файле должен быть объект JSON")
        tov, istok = zagruzit_ceny(a.bez_seti)
        z = podbor(d, tov)
    except (Oshibka, json.JSONDecodeError, OSError) as e:
        sys.exit(f"Ошибка: {e}")
    print(json.dumps(dict(z, ceny=istok), ensure_ascii=False, indent=1) if a.json else otchet(z, istok))


if __name__ == "__main__":
    main()
