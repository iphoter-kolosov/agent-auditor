# Agent failure map

**Verified quotes 48/52 (92.3%).** Not found 4.
The corpus has 90 runs, 45 resolved and 45 unresolved, 8701 steps and about 1805766 tokens.

Frequencies are computed from the unique ids the model listed that exist in the corpus. Status verified means a literal match of the quote in the cited step. Semantic classification and completeness of the list are left to the reader.

| Type | Affected | Resolved | Unresolved | Quotes verified |
|---|---:|---:|---:|---:|
| One-site fix leaves a parallel call path on the old value | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 6/6 (100.0%) |
| Reused constructor/helper whose contract only holds for the reported input | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 6/6 (100.0%) |
| Bypassed or loosened the failing value instead of normalizing the operands | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 7/8 (87.5%) |
| Edits spread into shared infrastructure beyond the reported module | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 6/6 (100.0%) |
| Degenerate repetition of an unparseable tool call | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 5/5 (100.0%) |
| Submitted after a smoke test or an abandoned build | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 3/5 (60.0%) |
| Patched the caller instead of the shared mutating component | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 7/8 (87.5%) |
| Submitted patch.txt with unrelated environment-compatibility edits | 4/90 (4.4%) | 0/45 (0.0%) | 4/45 (8.9%) | 8/8 (100.0%) |

## One-site fix leaves a parallel call path on the old value

**Stage.** edit stage (+): first appears when the first source edit resolves the value at a single call site

**Mechanism.** The changed parameter is consumed in more than one place, but the failed attempt updates only one of them. The sibling function still receives the raw constructor value, so the behavior it was supposed to make consistent stays inconsistent.

**Outcome difference (model).** 4/45; the successful attempt changes the value at every site that consumes it (preprocess\_data and lars\_path, both named and unnamed group parsers, unconditional .distinct(), both QDP case checks), while the failed attempt changes one site and leaves the sibling path on the old behavior.

**Agent fix.** Before editing, grep every consumer of the changed parameter or option and fix all of them in one pass; trigger: the same value is passed to more than one function or handled by more than one parser.

| Step | Quote | Status |
|---|---|---|
| \[T0002.s39\] | X, y, self.fit\_intercept, self.normalize, self.copy\_X) | verified |
| \[T0001.s14\] | X, y, self.fit\_intercept, self.normalize, copy\_X) | verified |
| \[T0034.s60\] | +            if isinstance(limit\_choices\_to, Q): | verified |
| \[T0033.s94\] | +            formfield.queryset = formfield.queryset.complex\_filter(limit\_choices\_to).distinct() | verified |
| \[T0049.s40\] | +    \_line\_type\_re = re.compile(\_type\_re, re.IGNORECASE) | verified |
| \[T0050.s97\] | +                if v.upper() == "NO": | verified |

\[T0001.s14\] is missing from affected\_ids.

\[T0033.s94\] is missing from affected\_ids.

\[T0050.s97\] is missing from affected\_ids.

## Reused constructor/helper whose contract only holds for the reported input

**Stage.** edit stage (+): first appears at the first edit that reuses a constructor or helper

**Mechanism.** A helper is reused assuming a positional or structural invariant (attrs\[0\] is x, get\_position uses the parent coordinate frame, list() copies one iterable, could\_extract\_minus\_sign is reliable). For the generic input the invariant does not hold, so the result is wrong or an existing test breaks.

**Outcome difference (model).** 4/45; the successful attempt branches on the special case while keeping the generic path (\_make for namedtuples, explicit cell computation without figure margins, explicit scalar guard, a predicate verified on Adjoint), while the failed attempt applies the helper directly to every input.

**Agent fix.** Before reusing a constructor or helper, run it on the generic input as well as the special one and prefer a predicate that has been tested on a non-matching expression; trigger: the helper is called with an unpacked iterator, a positional index, or a sign-extraction predicate.

| Step | Quote | Status |
|---|---|---|
| \[T0056.s25\] | +            return type(value)(\*( | verified |
| \[T0055.s89\] | +            if hasattr(type(value), '\_make'): | verified |
| \[T0036.s52\] | +        bbox = self.\_subplotspec.get\_position(self.\_parent) | verified |
| \[T0035.s143\] | +        cell\_h = 1.0 / (nrows + hspace \* (nrows - 1)) | verified |
| \[T0012.s178\] | could\_extract\_minus\_sign: True | verified |
| \[T0012.s216\] | +    if a.is\_Mul or a.is\_MatMul: | verified |

\[T0055.s89\] is missing from affected\_ids.

\[T0035.s143\] is missing from affected\_ids.

\[T0012.s178\] is missing from affected\_ids.

\[T0012.s216\] is missing from affected\_ids.

Fewer than three affected runs have a verified quote.

## Bypassed or loosened the failing value instead of normalizing the operands

**Stage.** edit stage (+): first appears when the failing value is swallowed, reordered, or appended as text

**Mechanism.** When the value computation raises or returns the wrong magnitude, the failed attempt either catches the exception, swaps the operation order, or concatenates the missing factor onto the label. The underlying conversion stays non-total, so other input combinations still fail or produce wrong labels.

**Outcome difference (model).** 4/45; the successful attempt makes the conversion total or guards the helper before it is called (surds check before split\_surds, try/except around to\_native\_string, extracting p.p/p.q and q.p/q.q first, multiplying labels by the numeric offset), while the failed attempt hides the error or patches the output text.

**Agent fix.** When an expression raises or prints a wrong magnitude, convert both operands to the canonical numeric type first and keep the original guarantee; trigger: an exception is raised inside the value computation or a label loses its scale factor.

| Step | Quote | Status |
|---|---|---|
| \[T0018.s107\] | +    except Exception: | verified |
| \[T0017.s98\] | +            surds = \[x for x in pargs if x.as\_coeff\_Mul()\[1\].is\_Pow\] | verified |
| \[T0045.s85\] | +            return data | verified |
| \[T0046.s58\] | +            except (UnicodeDecodeError, UnicodeEncodeError): | verified |
| \[T0053.s7\] | Rational("0.5", "100"): 1/100100 | not_found |
| \[T0054.s71\] | +        p, q = p\_p \* q\_q, q\_p \* p\_q | verified |
| \[T0010.s267\] | +                labels = \[f"{label}{offset}" for label in labels\] | verified |
| \[T0009.s73\] | \['3000000', '4000000', '5000000', '6000000'\] | verified |

\[T0017.s98\] is missing from affected\_ids.

\[T0046.s58\] is missing from affected\_ids.

\[T0054.s71\] is missing from affected\_ids.

\[T0009.s73\] is missing from affected\_ids.

## Edits spread into shared infrastructure beyond the reported module

**Stage.** edit stage (+): first appears when files or classes outside the reported module are touched

**Mechanism.** The fix modifies classes or functions shared by many options (the summation evaluator, the argparse action used by several options, canvas initialization order, the database client API) instead of the single reported path, increasing the blast radius without additional tests.

**Outcome difference (model).** 4/45; the successful attempt stays inside the module named by the issue (matexpr.\_entry, the two printer files, offsetbox pickling, the existing runshell\_db body), while the failed attempt also rewrites shared code (eval\_sum, \_DoNothingAction, FigureCanvasBase.\_\_init\_\_, a new client API).

**Agent fix.** Restrict edits to the module named by the traceback and its direct helpers; trigger: a fix requires changing a class or function that is registered or used by more than one option.

| Step | Quote | Status |
|---|---|---|
| \[T0006.s53\] | +                return eval\_sum(f.args\[0\].expr, limits) | verified |
| \[T0005.s67\] | +        return KroneckerDelta(i, j) | verified |
| \[T0044.s57\] | +        figure.set\_canvas(self) | verified |
| \[T0043.s159\] | +    def \_\_getstate\_\_(self): | verified |
| \[T0031.s63\] | +            subprocess.run(args, env=env, check=True) | verified |
| \[T0032.s13\] | def settings\_to\_cmd\_args\_env(cls, settings\_dict, parameters): | verified |

\[T0005.s67\] is missing from affected\_ids.

\[T0043.s159\] is missing from affected\_ids.

\[T0031.s63\] is missing from affected\_ids.

## Degenerate repetition of an unparseable tool call

**Stage.** command stage (-): first appears when a malformed tool call is emitted and then repeated

**Mechanism.** The agent emits the same malformed command (an unquoted Python list literal) dozens of times. The shell rejects it each time and no state changes, so the run makes no progress.

**Outcome difference (model).** 4/45; the successful attempt issues one parseable command per turn and produces real output, while the failed attempt repeats an unparseable one until the context is exhausted.

**Agent fix.** After a command fails with a shell parse error, stop and rewrite it as a single quoted string (or a heredoc) before issuing anything else; trigger: the same unparseable command is emitted twice.

| Step | Quote | Status |
|---|---|---|
| \[T0010.s62\] | \[0, 1000000, 2000000, 3000000, 4000000, 5000000\] | verified |
| \[T0071.s11\] | bash: line 1: \[1,: command not found | verified |
| \[T0078.s13\] | bash: line 1: \[\[django.contrib.contenttypes,: command not found | verified |
| \[T0080.s25\] | bash: line 1: \[\[\[0,: command not found | verified |
| \[T0009.s139\] | diff --git a/seaborn/\_core/scales.py b/seaborn/\_core/scales.py | verified |

\[T0009.s139\] is missing from affected\_ids.

## Submitted after a smoke test or an abandoned build

**Stage.** verification stage (-): first appears when the build or test run is abandoned

**Mechanism.** After a dependency or build failure, or a single import check, the agent decides the change is correct and submits without ever running the project's test command for the touched module.

**Outcome difference (model).** 4/45; the successful attempt runs the project's test command for the touched module and iterates on failures, while the failed attempt submits after a smoke import, a timeout, or an unverified last edit.

**Agent fix.** Do not submit until the test command for the touched module has run to completion after the final edit; trigger: the build ends with a dependency error or only an import check succeeded.

| Step | Quote | Status |
|---|---|---|
| \[T0002.s38\] | The build is taking too long. | verified |
| \[T0004.s162\] | Fix applied! | verified |
| \[T0032.s16\] | Import OK | not_found |
| \[T0003.s69\] | 100 passed | not_found |
| \[T0043.s145\] | 118 passed, 10 skipped in 41.11s | verified |

\[T0043.s145\] is missing from affected\_ids.

Fewer than three affected runs have a verified quote.

## Patched the caller instead of the shared mutating component

**Stage.** edit stage (+): first appears when the patch is placed in the caller rather than in the shared helper

**Mechanism.** The bad value originates in a shared component that mutates its attrs input, simplifies its path, or yields intermediate results. The failed attempt copies or filters at the caller, leaving the component buggy for every other caller.

**Outcome difference (model).** 4/45; the successful attempt fixes the component that produces the bad value (CheckboxInput attrs copy, merge\_attrs scalar guard, \_update\_patch\_limits simplify=False, deferring adjustable results to the final name), while the failed attempt patches only the caller and keeps the intermediate/wrong values flowing.

**Agent fix.** Locate the component that mutates or simplifies the value and fix it there first, then adjust the caller; trigger: a helper modifies its input dict or a path is simplified before limits are measured.

| Step | Quote | Status |
|---|---|---|
| \[T0070.s135\] | +                name + '\_%s' % i, widget\_value, {\*\*final\_attrs}, | not_found |
| \[T0069.s168\] | +            attrs = {} if attrs is None else attrs.copy() | verified |
| \[T0013.s44\] | +        def \_where\_x\_first(x, cond, y): | verified |
| \[T0014.s117\] | +        keep\_attrs = lambda attrs, context: {} if \_is\_scalar(x, include\_0d=True) else (attrs\[1\] if len(attrs) &gt; 1 else {}) | verified |
| \[T0027.s117\] | +                        self.update\_datalim(vertices, updatex=(orientation == 'horizontal'), | verified |
| \[T0028.s75\] | +        for curve, code in p.iter\_bezier(simplify=False): | verified |
| \[T0008.s62\] | +                if name not in processed\_adjustable\_paths or hashed\_name != processed\_adjustable\_paths\[name\]: | verified |
| \[T0007.s76\] | +        for name in sorted(adjustable\_results, key=path\_level, reverse=True): | verified |

\[T0069.s168\] is missing from affected\_ids.

\[T0014.s117\] is missing from affected\_ids.

\[T0028.s75\] is missing from affected\_ids.

\[T0007.s76\] is missing from affected\_ids.

## Submitted patch.txt with unrelated environment-compatibility edits

**Stage.** submission stage (-): first appears when patch.txt contains files unrelated to the issue

**Mechanism.** To import the project on the current Python, the agent edits collections-compatibility imports in unrelated modules and then includes those edits in the submitted patch. The patch mixes the target fix with environment shims, unlike the successful twin whose patch.txt names only the target file.

**Outcome difference (model).** 4/45; the observable difference is that the successful attempt's patch.txt contains only the target source file, while the failed attempt's patch.txt also carries collections-compatibility edits for unrelated modules.

**Agent fix.** Keep environment shims out of the submitted diff: when the test environment needs a compatibility edit to import, apply it outside the patch scope (or revert it) before running git diff; trigger: an import edit is made in a file that the issue does not name.

| Step | Quote | Status |
|---|---|---|
| \[T0029.s38\] | +from collections.abc import Mapping | verified |
| \[T0040.s40\] | +    from collections.abc import MutableMapping | verified |
| \[T0058.s149\] | +from collections.abc import Mapping | verified |
| \[T0006.s53\] | +    from collections.abc import MutableMapping | verified |
| \[T0030.s117\] | diff --git a/sympy/core/evalf.py b/sympy/core/evalf.py | verified |
| \[T0039.s84\] | diff --git a/sympy/combinatorics/permutations.py b/sympy/combinatorics/permutations.py | verified |
| \[T0057.s91\] | diff --git a/sympy/core/function.py b/sympy/core/function.py | verified |
| \[T0005.s67\] | diff --git a/sympy/matrices/expressions/matexpr.py b/sympy/matrices/expressions/matexpr.py | verified |

\[T0030.s117\] is missing from affected\_ids.

\[T0039.s84\] is missing from affected\_ids.

\[T0057.s91\] is missing from affected\_ids.

\[T0005.s67\] is missing from affected\_ids.
