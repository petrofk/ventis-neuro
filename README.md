<img src="znachok.svg" width="120" alt="Вентис Нейро: ладонь с шестью пальцами и буквой В">

# Вентис_нейро

Скилл для нейросетей. Подбирает систему воздуховодов VentyFlex (Вентифлекс) по проекту, планировке или списку комнат:
считает воздух, трубы, коллекторы, коробки и крепеж, выдает спецификацию с артикулами и ценами [ventys.ru](https://ventys.ru).

## Быстрый старт

Вставьте в свою нейросеть и приложите проект:

```text
Установи скилл Вентис_нейро из https://github.com/petrofk/ventis-neuro (папка skills/ventis-neuro).
Если устанавливать скиллы не умеешь, прочитай https://ventys.ru/neuro/skill.md и работай по этой инструкции.
Если я еще не приложил проект, попроси его у меня, а если проекта нет, задай мне вопросы. Сам файлы на компьютере не ищи. Затем подбери оборудование и комплектующие VentyFlex.
```

## Установка вручную

| Нейросеть | Как установить |
|---|---|
| Claude Code | `claude plugin marketplace add petrofk/ventis-neuro`, затем `claude plugin install ventis-neuro@ventis` |
| Claude (сайт и приложение) | Скачайте [ventis-neuro.zip](https://ventys.ru/neuro/ventis-neuro.zip). Plugins → Add → Upload plugin. В старом меню: Customize → Skills → «+» → Upload a skill. В настройках должно быть включено выполнение кода |
| ChatGPT Business, Enterprise, Edu | Plugins → Plugin Directory → Skills → Add → Upload from your computer, тот же архив |
| Codex, Cursor и другие агенты | `npx skills add petrofk/ventis-neuro` (нужен Node.js 22.20+) |
| Gemini CLI | `gemini skills install https://github.com/petrofk/ventis-neuro.git --path skills/ventis-neuro` |
| Чат без скиллов | Приложите к сообщению файл [skill.md](https://ventys.ru/neuro/skill.md) |

## Что понадобится

Дом или квартира, помещения с площадями, высота потолков, число жильцов, тип плиты. Если есть проект вентиляции,
достаточно его. Длины трасс уточнят количество бухт.

## Расчет без нейросети

```bash
python3 skills/ventis-neuro/scripts/podbor.py skills/ventis-neuro/assets/primer.json
```

Нужен Python 3.8+, сторонних библиотек нет. Скрипт скачивает открытый прайс ventys.ru и ничего не отправляет.
С ключом `--bez-seti` работает без интернета.

## Важно

Это предварительный подбор, а не проект вентиляции. Перед заказом отправьте его инженерам Вентис:
[расчет проекта](https://ventys.ru/raschet-proekta/), info@ventys.ru, +7 (495) 191-90-45.
Ваш проект обрабатывает нейросеть, в которую вы его загрузили, по ее правилам. Вентис его не получает, пока вы сами не отправите.

Код и тексты: лицензия MIT. Названия и логотипы «Вентис» и VentyFlex в лицензию не входят.
