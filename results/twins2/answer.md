{
  "total_records": 90,
  "findings": [
    {
      "name": "Правка одного из симметричных путей",
      "stage": "правка исходников после локализации дефекта",
      "mechanism": "Агент исправляет только то место, где увидел симптом (один вызов, одну ветку, одну строку), и не проверяет параллельный путь, использующий тот же параметр, поэтому итоговое поведение остаётся несогласованным.",
      "count": 4,
      "affected_ids": ["T0002", "T0045", "T0049", "T0068"],
      "evidence": [
        {"ref": "[T0002.s39]", "quote": "            X, y, self.fit_intercept, self.normalize, self.copy_X)"},
        {"ref": "[T0001.s23]", "quote": "+            X, y, self.fit_intercept, self.normalize, copy_X)"},
        {"ref": "[T0045.s73]", "quote": "+            return data"},
        {"ref": "[T0046.s58]", "quote": "+            except (UnicodeDecodeError, UnicodeEncodeError):"},
        {"ref": "[T0049.s46]", "quote": "+    _line_type_re = re.compile(_type_re, re.IGNORECASE)"},
        {"ref": "[T0050.s105]", "quote": "+                if v.upper() == \"NO\":"},
        {"ref": "[T0068.s85]", "quote": "+        lines = [lines[idx]] + lines + [lines[idx]]"},
        {"ref": "[T0067.s137]", "quote": "+        self.data.start_line = len(self.header.header_rows) + 2"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы покрывают оба пути: T0001 передаёт copy_X и в _preprocess_data, и в lars_path; T0046 сохраняет ASCII-декодирование с fallback на bytes; T0050 правит и регэксп, и сравнение \"NO\"; T0067 согласует write и start_line для чтения.",
      "agent_fix": "Если параметр встречается в нескольких вызовах, после первой правки найти все вхождения по имени и исправить их; затем повторить исходный пример для каждого пути."
    },
    {
      "name": "Цикл повтора одной и той же неудачной команды",
      "stage": "исполнение команд и проверка результата",
      "mechanism": "Команда завершается ошибкой shell (неверные кавычки или экранирование), но агент повторяет ту же строку без изменения стратегии и не анализирует ошибку.",
      "count": 4,
      "affected_ids": ["T0010", "T0071", "T0078", "T0080"],
      "evidence": [
        {"ref": "[T0010.s51]", "quote": "bash: line 1: [[0,: command not found"},
        {"ref": "[T0071.s11]", "quote": "bash: line 1: [1,: command not found"},
        {"ref": "[T0078.s11]", "quote": "bash: line 1: [[django.contrib.contenttypes,: command not found"},
        {"ref": "[T0080.s23]", "quote": "bash: line 1: [[[0,: command not found"},
        {"ref": "[T0072.s34]", "quote": "Ran 43 tests in 0.049s"},
        {"ref": "[T0077.s43]", "quote": "Ran 60 tests in 0.124s"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы после первой ошибки меняют форму команды и доходят до исполняемой проверки (T0072: 43 теста; T0077: 60 тестов), в провалившихся одна и та же строка повторяется десятки раз.",
      "agent_fix": "После первой ошибки shell разобрать её причину (кавычки, экранирование) и переписать команду; не повторять идентичную строку."
    },
    {
      "name": "Завершение без прогона профильного теста",
      "stage": "проверка после правки",
      "mechanism": "Агент либо не запускает тесты затронутого модуля, либо, увидев падение, объявляет его уже существующим или не связанным и завершает работу.",
      "count": 6,
      "affected_ids": ["T0004", "T0032", "T0062", "T0076", "T0090"],
      "evidence": [
        {"ref": "[T0004.s145]", "quote": "AssertionError: \\frac{7}{3}"},
        {"ref": "[T0032.s44]", "quote": "ModuleNotFoundError: No module named 'model_forms'"},
        {"ref": "[T0062.s21]", "quote": "ModuleNotFoundError: No module named 'sklearn.utils.murmurhash'"},
        {"ref": "[T0076.s32]", "quote": "The alabaster extension used by this project needs at least Sphinx v6.2; it therefore cannot be built with this version."},
        {"ref": "[T0090.s65]", "quote": "TypeError: get_module_files() got an unexpected keyword argument 'ignore_list'"},
        {"ref": "[T0003.s70]", "quote": "================= tests finished: 100 passed, in 3.04 seconds ================="},
        {"ref": "[T0031.s23]", "quote": "Ran 6 tests in 0.001s"},
        {"ref": "[T0061.s99]", "quote": "n_init=10: Match = True"},
        {"ref": "[T0075.s46]", "quote": "tests/test_directive_code.py::test_LiteralIncludeReader_prepend PASSED   [ 33%]"},
        {"ref": "[T0089.s130]", "quote": "5 passed, 1733 deselected, 3 warnings in 0.75s"}
      ],
      "outcome_difference": "Провалившиеся: 5/45; решённые: 1/45 (T0066 тоже не прогнал полный набор). Удачные близнецы доводят правку до исполнения профильного набора (T0003: 100 тестов печати; T0031: 6 dbshell-тестов; T0061: проверка n_init; T0075: тесты LiteralIncludeReader; T0089: профильные подмножества), провалившиеся завершают работу, не устранив причину неработоспособности теста.",
      "agent_fix": "Перед завершением запустить тест затронутого модуля; падение считать блокером, пока на чистом дереве не доказано, что оно было до правки."
    },
    {
      "name": "Правка общего компонента вместо локальной ветки",
      "stage": "выбор места правки",
      "mechanism": "Вместо локального изменения одной опции или метода агент меняет общий класс либо глобальную функцию, от которой зависят другие опции и сценарии.",
      "count": 4,
      "affected_ids": ["T0006", "T0023", "T0026", "T0044"],
      "evidence": [
        {"ref": "[T0006.s55]", "quote": "+            full_range_cond = Interval(a, b).as_relational(i)"},
        {"ref": "[T0005.s61]", "quote": "+        return KroneckerDelta(i, j)"},
        {"ref": "[T0023.s135]", "quote": "+        kwargs['missing_args_message'] = self.missing_args_message"},
        {"ref": "[T0024.s35]", "quote": "+        kwargs.setdefault(\"action\", self.CommandSubParsersAction)"},
        {"ref": "[T0026.s73]", "quote": "@@ -45,6 +45,33 @@ class _DoNothingAction(_CallbackAction):"},
        {"ref": "[T0025.s53]", "quote": "+                \"kwargs\": {\"nargs\": 0},"},
        {"ref": "[T0044.s54]", "quote": "lib/matplotlib/backend_bases.py |  2 +-"},
        {"ref": "[T0043.s159]", "quote": "+        state.pop(\"canvas\")"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы ограничивают изменение одной точкой (T0005: только Identity._entry; T0024: setdefault для action; T0025: nargs=0 только у verbose и enable-all-extensions; T0043: только DraggableBase), провалившиеся меняют общий слой (eval_sum, add_subparsers, _DoNothingAction, FigureCanvasBase/Figure.set_canvas).",
      "agent_fix": "Перед правкой общего класса перечислить всех потребителей; если меняется поведение всех опций, сузить изменение до конкретной опции через её kwargs."
    },
    {
      "name": "Неверный слой или абстракция для исправления",
      "stage": "локализация причины",
      "mechanism": "Агент исправляет соседний слой (парсер вместо принтера, специфичный для hist код вместо общих лимитов patch, позиции с полями figure вместо нормализованных координат, SplitArrayWidget вместо CheckboxInput), из-за чего пример проходит, а механизм остаётся.",
      "count": 4,
      "affected_ids": ["T0004", "T0027", "T0036", "T0070"],
      "evidence": [
        {"ref": "[T0004.s97]", "quote": "inverse_denom = sympy.Pow(expr_bot, -1, evaluate=False)"},
        {"ref": "[T0003.s82]", "quote": "+            if isinstance(bi, Pow) and bi.exp.as_coeff_Mul()[0] < 0:"},
        {"ref": "[T0027.s117]", "quote": "+                        self.update_datalim(vertices, updatex=(orientation == 'horizontal'),"},
        {"ref": "[T0028.s75]", "quote": "+        for curve, code in p.iter_bezier(simplify=False):"},
        {"ref": "[T0036.s52]", "quote": "+        bbox = self._subplotspec.get_position(self._parent)"},
        {"ref": "[T0035.s143]", "quote": "+        cell_h = 1.0 / (nrows + hspace * (nrows - 1))"},
        {"ref": "[T0070.s75]", "quote": "+                name + '_%s' % i, widget_value, {**final_attrs},"},
        {"ref": "[T0069.s164]", "quote": "+            attrs = {} if attrs is None else attrs.copy()"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы правят слой, где рождается неверное представление (T0003: StrPrinter; T0028: _update_patch_limits с iter_bezier(simplify=False); T0035: позиции подфигур в нормализованных координатах [0,1]; T0069: CheckboxInput.get_context копирует attrs).",
      "agent_fix": "Проследить неверное значение до класса, который его формирует (печать, лимиты, координаты, виджет), и менять его, а не потребителя."
    },
    {
      "name": "Слишком узкая правка под конкретный пример",
      "stage": "правка исходников",
      "mechanism": "Исправление рассчитано на один приведённый вход: учитывается конкретный тип, один разделитель или один символ, а остальные допустимые варианты того же параметра остаются необработанными.",
      "count": 5,
      "affected_ids": ["T0008", "T0016", "T0021", "T0034", "T0065"],
      "evidence": [
        {"ref": "[T0008.s62]", "quote": "+                if name not in processed_adjustable_paths or hashed_name != processed_adjustable_paths[name]:"},
        {"ref": "[T0007.s78]", "quote": "+        for name in sorted(adjustable_results, key=path_level, reverse=True):"},
        {"ref": "[T0016.s115]", "quote": "+        if element.is_Symbol and element not in s.free_symbols:"},
        {"ref": "[T0015.s65]", "quote": "+        return self.args[1]"},
        {"ref": "[T0021.s63]", "quote": "+                group_pattern_and_name.append((pattern[start:], group_name))"},
        {"ref": "[T0022.s55]", "quote": "+            group_indices.append((start, len(pattern)))"},
        {"ref": "[T0034.s60]", "quote": "+            if isinstance(limit_choices_to, Q):"},
        {"ref": "[T0033.s94]", "quote": "+            formfield.queryset = formfield.queryset.complex_filter(limit_choices_to).distinct()"},
        {"ref": "[T0065.s65]", "quote": "+            elif char == \",\" and paren_depth == 0 and bracket_depth == 0:"},
        {"ref": "[T0066.s64]", "quote": "+        if char == \",\" and not in_char_class and brace_depth == 0:"}
      ],
      "outcome_difference": "Провалившиеся: 5/45; решённые: 0/45. Удачные близнецы формулируют общее правило: T0007 откладывает все adjustable-результаты до конца, T0015 возвращает множество без дополнительных условий, T0022 правит обе функции, T0033 применяет distinct всегда, T0066 разбирает запятые с учётом скобок и классов символов.",
      "agent_fix": "После правки прогнать варианты входа (другой тип, разделитель, вложенность); если вариант ломается, обобщить условие."
    },
    {
      "name": "Откат и повтор того же решения без новой гипотезы",
      "stage": "итерации после неудачной проверки",
      "mechanism": "Правка откатывается (git checkout или stash), затем применяется почти та же идея снова; цикл повторяется без нового понимания причины.",
      "count": 4,
      "affected_ids": ["T0004", "T0010", "T0044", "T0068"],
      "evidence": [
        {"ref": "[T0004.s147]", "quote": "Updated 1 path from the index"},
        {"ref": "[T0010.s241]", "quote": "Saved working directory and index state WIP on master: d363e64a SWE-bench"},
        {"ref": "[T0044.s33]", "quote": "Updated 1 path from the index"},
        {"ref": "[T0068.s83]", "quote": "Updated 1 path from the index"},
        {"ref": "[T0043.s129]", "quote": "Saved working directory and index state WIP on main: 04cd8ebf0d SWE-bench"},
        {"ref": "[T0057.s63]", "quote": "Dropped refs/stash@{0} (85a34b17ae983b8276bac63ccfe13c5e75c32f35)"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы используют откат как контролируемый эксперимент (T0043: stash/pop вокруг проверки базовой линии; T0057: откат для проверки исходного поведения) и после него меняют гипотезу, а провалившиеся возвращают ту же правку.",
      "agent_fix": "Перед повторным применением сформулировать, что изменилось в гипотезе; иначе остановиться и прочитать код или тест."
    },
    {
      "name": "Прогон без итогового патча",
      "stage": "завершение",
      "mechanism": "Агент не доводит работу до создания патча: застревает на ошибочных командах или бесконечных циклах, целевой файл так и не изменён.",
      "count": 4,
      "affected_ids": ["T0044", "T0071", "T0078", "T0080"],
      "evidence": [
        {"ref": "[T0044.s54]", "quote": "lib/matplotlib/backend_bases.py |  2 +-"},
        {"ref": "[T0071.s11]", "quote": "bash: line 1: [1,: command not found"},
        {"ref": "[T0078.s11]", "quote": "bash: line 1: [[django.contrib.contenttypes,: command not found"},
        {"ref": "[T0080.s23]", "quote": "bash: line 1: [[[0,: command not found"},
        {"ref": "[T0043.s159]", "quote": "+        state.pop(\"canvas\")"},
        {"ref": "[T0079.s37]", "quote": "+        elif operand is not None and operand.mask is None:"}
      ],
      "outcome_difference": "Провалившиеся: 4/45; решённые: 0/45. Удачные близнецы завершают прогон валидным патчем (T0043: offsetbox.py; T0072: datastructures.py; T0077: sitemaps/__init__.py; T0079: ndarithmetic.py), провалившиеся застревают на ошибочных командах и не создают patch.txt.",
      "agent_fix": "Если за N шагов целевой файл не изменён, остановиться и сменить стратегию; не повторять команды."
    }
  ]
}