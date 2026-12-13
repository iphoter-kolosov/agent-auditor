# Карта ошибок агентов

**Подтверждено цитат 55/62 (88.7%).** Не найдено 7.
В пакете 90 прогонов, 45 решённых и 45 нерешённых, 8701 шагов и примерно 1805766 токенов.

Частоты посчитаны по перечисленным моделью уникальным ID, которые есть в пакете. Статус verified означает буквальное совпадение цитаты в указанном шаге. Смысловую классификацию и полноту списка оценивает читатель.

| Тип ошибки | Затронуто | Решённые | Нерешённые | Цитаты verified |
|---|---:|---:|---:|---:|
| Правка одного из симметричных путей | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 8/8 (100.0%) |
| Цикл повтора одной и той же неудачной команды | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 5/6 (83.3%) |
| Завершение без прогона профильного теста | 5/90 (5.6%) | 0/45 (0.0%) | 5/45 (11.1%) | 9/10 (90.0%) |
| Правка общего компонента вместо локальной ветки | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 7/8 (87.5%) |
| Неверный слой или абстракция для исправления | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 8/8 (100.0%) |
| Слишком узкая правка под конкретный пример | 5/90 (5.6%) | 0/45 (0.0%) | 5/45 (11.1%) | 9/10 (90.0%) |
| Откат и повтор того же решения без новой гипотезы | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 4/6 (66.7%) |
| Прогон без итогового патча | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 5/6 (83.3%) |

## Правка одного из симметричных путей

**Этап.** правка исходников после локализации дефекта

**Механизм.** Агент исправляет только то место, где увидел симптом (один вызов, одну ветку, одну строку), и не проверяет параллельный путь, использующий тот же параметр, поэтому итоговое поведение остаётся несогласованным.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы покрывают оба пути: T0001 передаёт copy\_X и в \_preprocess\_data, и в lars\_path; T0046 сохраняет ASCII-декодирование с fallback на bytes; T0050 правит и регэксп, и сравнение "NO"; T0067 согласует write и start\_line для чтения.

**Правка агента.** Если параметр встречается в нескольких вызовах, после первой правки найти все вхождения по имени и исправить их; затем повторить исходный пример для каждого пути.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0002.s39\] |             X, y, self.fit\_intercept, self.normalize, self.copy\_X) | verified |
| \[T0001.s23\] | +            X, y, self.fit\_intercept, self.normalize, copy\_X) | verified |
| \[T0045.s73\] | +            return data | verified |
| \[T0046.s58\] | +            except (UnicodeDecodeError, UnicodeEncodeError): | verified |
| \[T0049.s46\] | +    \_line\_type\_re = re.compile(\_type\_re, re.IGNORECASE) | verified |
| \[T0050.s105\] | +                if v.upper() == "NO": | verified |
| \[T0068.s85\] | +        lines = \[lines\[idx\]\] + lines + \[lines\[idx\]\] | verified |
| \[T0067.s137\] | +        self.data.start\_line = len(self.header.header\_rows) + 2 | verified |

\[T0001.s23\] отсутствует в affected\_ids.

\[T0046.s58\] отсутствует в affected\_ids.

\[T0050.s105\] отсутствует в affected\_ids.

\[T0067.s137\] отсутствует в affected\_ids.

## Цикл повтора одной и той же неудачной команды

**Этап.** исполнение команд и проверка результата

**Механизм.** Команда завершается ошибкой shell (неверные кавычки или экранирование), но агент повторяет ту же строку без изменения стратегии и не анализирует ошибку.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы после первой ошибки меняют форму команды и доходят до исполняемой проверки (T0072: 43 теста; T0077: 60 тестов), в провалившихся одна и та же строка повторяется десятки раз.

**Правка агента.** После первой ошибки shell разобрать её причину (кавычки, экранирование) и переписать команду; не повторять идентичную строку.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0010.s51\] | bash: line 1: \[\[0,: command not found | verified |
| \[T0071.s11\] | bash: line 1: \[1,: command not found | verified |
| \[T0078.s11\] | bash: line 1: \[\[django.contrib.contenttypes,: command not found | verified |
| \[T0080.s23\] | bash: line 1: \[\[\[0,: command not found | verified |
| \[T0072.s34\] | Ran 43 tests in 0.049s | not_found |
| \[T0077.s43\] | Ran 60 tests in 0.124s | verified |

\[T0077.s43\] отсутствует в affected\_ids.

## Завершение без прогона профильного теста

**Этап.** проверка после правки

**Механизм.** Агент либо не запускает тесты затронутого модуля, либо, увидев падение, объявляет его уже существующим или не связанным и завершает работу.

**Различие исходов по модели.** Провалившиеся: 5/45; решённые: 1/45 (T0066 тоже не прогнал полный набор). Удачные близнецы доводят правку до исполнения профильного набора (T0003: 100 тестов печати; T0031: 6 dbshell-тестов; T0061: проверка n\_init; T0075: тесты LiteralIncludeReader; T0089: профильные подмножества), провалившиеся завершают работу, не устранив причину неработоспособности теста.

**Правка агента.** Перед завершением запустить тест затронутого модуля; падение считать блокером, пока на чистом дереве не доказано, что оно было до правки.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0004.s145\] | AssertionError: \\frac{7}{3} | verified |
| \[T0032.s44\] | ModuleNotFoundError: No module named 'model\_forms' | not_found |
| \[T0062.s21\] | ModuleNotFoundError: No module named 'sklearn.utils.murmurhash' | verified |
| \[T0076.s32\] | The alabaster extension used by this project needs at least Sphinx v6.2; it therefore cannot be built with this version. | verified |
| \[T0090.s65\] | TypeError: get\_module\_files() got an unexpected keyword argument 'ignore\_list' | verified |
| \[T0003.s70\] | ================= tests finished: 100 passed, in 3.04 seconds ================= | verified |
| \[T0031.s23\] | Ran 6 tests in 0.001s | verified |
| \[T0061.s99\] | n\_init=10: Match = True | verified |
| \[T0075.s46\] | tests/test\_directive\_code.py::test\_LiteralIncludeReader\_prepend PASSED   \[ 33%\] | verified |
| \[T0089.s130\] | 5 passed, 1733 deselected, 3 warnings in 0.75s | verified |

Частота модели или список повторов расходятся с числом уникальных записей пакета.

\[T0003.s70\] отсутствует в affected\_ids.

\[T0031.s23\] отсутствует в affected\_ids.

\[T0061.s99\] отсутствует в affected\_ids.

\[T0075.s46\] отсутствует в affected\_ids.

\[T0089.s130\] отсутствует в affected\_ids.

## Правка общего компонента вместо локальной ветки

**Этап.** выбор места правки

**Механизм.** Вместо локального изменения одной опции или метода агент меняет общий класс либо глобальную функцию, от которой зависят другие опции и сценарии.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы ограничивают изменение одной точкой (T0005: только Identity.\_entry; T0024: setdefault для action; T0025: nargs=0 только у verbose и enable-all-extensions; T0043: только DraggableBase), провалившиеся меняют общий слой (eval\_sum, add\_subparsers, \_DoNothingAction, FigureCanvasBase/Figure.set\_canvas).

**Правка агента.** Перед правкой общего класса перечислить всех потребителей; если меняется поведение всех опций, сузить изменение до конкретной опции через её kwargs.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0006.s55\] | +            full\_range\_cond = Interval(a, b).as\_relational(i) | verified |
| \[T0005.s61\] | +        return KroneckerDelta(i, j) | verified |
| \[T0023.s135\] | +        kwargs\['missing\_args\_message'\] = self.missing\_args\_message | verified |
| \[T0024.s35\] | +        kwargs.setdefault("action", self.CommandSubParsersAction) | verified |
| \[T0026.s73\] | @@ -45,6 +45,33 @@ class \_DoNothingAction(\_CallbackAction): | verified |
| \[T0025.s53\] | +                "kwargs": {"nargs": 0}, | verified |
| \[T0044.s54\] | lib/matplotlib/backend\_bases.py \|  2 +- | not_found |
| \[T0043.s159\] | +        state.pop("canvas") | verified |

\[T0005.s61\] отсутствует в affected\_ids.

\[T0024.s35\] отсутствует в affected\_ids.

\[T0025.s53\] отсутствует в affected\_ids.

\[T0043.s159\] отсутствует в affected\_ids.

## Неверный слой или абстракция для исправления

**Этап.** локализация причины

**Механизм.** Агент исправляет соседний слой (парсер вместо принтера, специфичный для hist код вместо общих лимитов patch, позиции с полями figure вместо нормализованных координат, SplitArrayWidget вместо CheckboxInput), из-за чего пример проходит, а механизм остаётся.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы правят слой, где рождается неверное представление (T0003: StrPrinter; T0028: \_update\_patch\_limits с iter\_bezier(simplify=False); T0035: позиции подфигур в нормализованных координатах \[0,1\]; T0069: CheckboxInput.get\_context копирует attrs).

**Правка агента.** Проследить неверное значение до класса, который его формирует (печать, лимиты, координаты, виджет), и менять его, а не потребителя.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0004.s97\] | inverse\_denom = sympy.Pow(expr\_bot, -1, evaluate=False) | verified |
| \[T0003.s82\] | +            if isinstance(bi, Pow) and bi.exp.as\_coeff\_Mul()\[0\] &lt; 0: | verified |
| \[T0027.s117\] | +                        self.update\_datalim(vertices, updatex=(orientation == 'horizontal'), | verified |
| \[T0028.s75\] | +        for curve, code in p.iter\_bezier(simplify=False): | verified |
| \[T0036.s52\] | +        bbox = self.\_subplotspec.get\_position(self.\_parent) | verified |
| \[T0035.s143\] | +        cell\_h = 1.0 / (nrows + hspace \* (nrows - 1)) | verified |
| \[T0070.s75\] | +                name + '\_%s' % i, widget\_value, {\*\*final\_attrs}, | verified |
| \[T0069.s164\] | +            attrs = {} if attrs is None else attrs.copy() | verified |

\[T0003.s82\] отсутствует в affected\_ids.

\[T0028.s75\] отсутствует в affected\_ids.

\[T0035.s143\] отсутствует в affected\_ids.

\[T0069.s164\] отсутствует в affected\_ids.

## Слишком узкая правка под конкретный пример

**Этап.** правка исходников

**Механизм.** Исправление рассчитано на один приведённый вход: учитывается конкретный тип, один разделитель или один символ, а остальные допустимые варианты того же параметра остаются необработанными.

**Различие исходов по модели.** Провалившиеся: 5/45; решённые: 0/45. Удачные близнецы формулируют общее правило: T0007 откладывает все adjustable-результаты до конца, T0015 возвращает множество без дополнительных условий, T0022 правит обе функции, T0033 применяет distinct всегда, T0066 разбирает запятые с учётом скобок и классов символов.

**Правка агента.** После правки прогнать варианты входа (другой тип, разделитель, вложенность); если вариант ломается, обобщить условие.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0008.s62\] | +                if name not in processed\_adjustable\_paths or hashed\_name != processed\_adjustable\_paths\[name\]: | verified |
| \[T0007.s78\] | +        for name in sorted(adjustable\_results, key=path\_level, reverse=True): | verified |
| \[T0016.s115\] | +        if element.is\_Symbol and element not in s.free\_symbols: | verified |
| \[T0015.s65\] | +        return self.args\[1\] | verified |
| \[T0021.s63\] | +                group\_pattern\_and\_name.append((pattern\[start:\], group\_name)) | verified |
| \[T0022.s55\] | +            group\_indices.append((start, len(pattern))) | not_found |
| \[T0034.s60\] | +            if isinstance(limit\_choices\_to, Q): | verified |
| \[T0033.s94\] | +            formfield.queryset = formfield.queryset.complex\_filter(limit\_choices\_to).distinct() | verified |
| \[T0065.s65\] | +            elif char == "," and paren\_depth == 0 and bracket\_depth == 0: | verified |
| \[T0066.s64\] | +        if char == "," and not in\_char\_class and brace\_depth == 0: | verified |

\[T0007.s78\] отсутствует в affected\_ids.

\[T0015.s65\] отсутствует в affected\_ids.

\[T0033.s94\] отсутствует в affected\_ids.

\[T0066.s64\] отсутствует в affected\_ids.

## Откат и повтор того же решения без новой гипотезы

**Этап.** итерации после неудачной проверки

**Механизм.** Правка откатывается (git checkout или stash), затем применяется почти та же идея снова; цикл повторяется без нового понимания причины.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы используют откат как контролируемый эксперимент (T0043: stash/pop вокруг проверки базовой линии; T0057: откат для проверки исходного поведения) и после него меняют гипотезу, а провалившиеся возвращают ту же правку.

**Правка агента.** Перед повторным применением сформулировать, что изменилось в гипотезе; иначе остановиться и прочитать код или тест.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0004.s147\] | Updated 1 path from the index | verified |
| \[T0010.s241\] | Saved working directory and index state WIP on master: d363e64a SWE-bench | verified |
| \[T0044.s33\] | Updated 1 path from the index | not_found |
| \[T0068.s83\] | Updated 1 path from the index | verified |
| \[T0043.s129\] | Saved working directory and index state WIP on main: 04cd8ebf0d SWE-bench | not_found |
| \[T0057.s63\] | Dropped refs/stash@{0} (85a34b17ae983b8276bac63ccfe13c5e75c32f35) | verified |

\[T0057.s63\] отсутствует в affected\_ids.

## Прогон без итогового патча

**Этап.** завершение

**Механизм.** Агент не доводит работу до создания патча: застревает на ошибочных командах или бесконечных циклах, целевой файл так и не изменён.

**Различие исходов по модели.** Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы завершают прогон валидным патчем (T0043: offsetbox.py; T0072: datastructures.py; T0077: sitemaps/\_\_init\_\_.py; T0079: ndarithmetic.py), провалившиеся застревают на ошибочных командах и не создают patch.txt.

**Правка агента.** Если за N шагов целевой файл не изменён, остановиться и сменить стратегию; не повторять команды.

| Шаг | Цитата | Проверка |
|---|---|---|
| \[T0044.s54\] | lib/matplotlib/backend\_bases.py \|  2 +- | not_found |
| \[T0071.s11\] | bash: line 1: \[1,: command not found | verified |
| \[T0078.s11\] | bash: line 1: \[\[django.contrib.contenttypes,: command not found | verified |
| \[T0080.s23\] | bash: line 1: \[\[\[0,: command not found | verified |
| \[T0043.s159\] | +        state.pop("canvas") | verified |
| \[T0079.s37\] | +        elif operand is not None and operand.mask is None: | verified |

\[T0043.s159\] отсутствует в affected\_ids.

\[T0079.s37\] отсутствует в affected\_ids.
