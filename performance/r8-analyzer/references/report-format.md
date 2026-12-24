## 1. Configuration

*(Optional section for the report, omit if no relevant findings are present.)*

- **AGP version**: \[Current\] -\> Upgrade to 9.3.
- **Full mode** : Not enabled. Remove `android.enableR8.fullMode=false` from `gradle.properties`.
- **Optimized resource shrinking** : If AGP is 8.12 or 8.13, add `android.r8.optimizedResourceShrinking=true` to `gradle.properties`. From AGP 9.0 it's on by default.
- **Default ProGuard file** : Use `getDefaultProguardFile("proguard-android-optimize.txt")` instead of `proguard-android.txt`.

## 2. Global disable rules

*(Optional section for the report, omit if no relevant findings are present.)*

- \[Rule\]: Disables R8 globally. **Action** : Remove. If the rule is **Editable: no** in the Global rules table of `analysis_result.md`, use Section 4's library action instead.

If the codebase has `-dontobfuscate`, `-dontoptimize`, or `-dontshrink`, mention
it in this section or Section 4. Do the same for a negated keep rule that uses
the `!` inversion operator. For example, `-keep class !com.example.** { *; }`
matches every class except that package across the app and libraries. Recommend
removing the rule or replacing it with narrow rules for specific classes. The
**Negated rules** table of `analysis_result.md` lists the negated rules.

## 3. Optimization summary

- **Optimization score**: \[X\]% code is available for R8 optimizations (for example, inlining, merging). \[100-X\]% of codebase can't be optimized by R8.
- **Shrinking score**: \[X\]% of code will be optimized by R8 by removing unused classes, fields, and methods. \[100-X\]% of codebase contains redundant classes, fields, and methods that can't be removed by R8.
- **Obfuscation score**: \[X\]% of the codebase is available for R8 to obfuscate.

Increasing these scores increases the codebase available to R8 for
optimizations.

If the scores couldn't be measured, replace this section with one line that says
so and why. For example, the user might have declined the temporary
`settings.gradle(.kts)` change. Never print `N/A%` as a score.

## 4. Keep rules evaluation

### \[Rule text\]

- **Source** : \[The first part of the rule's **Source** column in `analysis_result.md`. It's `file:line` for a rule in the app's own files. Otherwise, it's the library, AGP defaults, or build-generated rules.\]
- **Keeps**: \[X\] items or \[X\] % of the codebase from optimization. Classes: \[X\], Fields: \[X\], Methods: \[X\] are prevented from optimization due to this keep rule.
- **Kept items summary** : \[Briefly describe the kept items, based on the rule's **Kept packages** and **Kept classes** columns. For example, write "Models and DTOs in the network layer" instead of listing raw class names.\]
- **Guidance** : *(Include if the rule matches a pattern in
  `references/inspect-rules.md`)* \[Explanation and remediation from `references/inspect-rules.md`\]
- **Action** : For a rule in the app's own files (**Editable: yes** in `analysis_result.md`), use **Remove** or **Refine** . **Remove** (Library or default config bundles rules, or negated `!` rule). **Refine** (Too broad, replace with narrow rules for specific classes: \[Surgical Rule\]). Any other rule has **Editable: no** , and its **Source** names the library, AGP defaults, or build-generated rules. For such a rule, write: **From \[library\] / AGP defaults.** Not editable in this project. To reduce this rule's impact, report it to the library owner with these numbers.

## 5. Subsumed keep rules

*(Optional section for the report, omit if no relevant findings are present.)*

### \[Redundant rules\]

- **Subsumed by**: \[Broader Rule\]
- **Action** : **Remove** if Section 4 keeps \[Broader Rule\] as is. If Section 4 recommends removing or refining \[Broader Rule\], write instead: **Covered
  only while \[Broader Rule\] stays**.

List only the rules in the **Subsumed rules in the project's files** table of
`analysis_result.md`. Leave out the table of subsumed rules from libraries, AGP
defaults or the build. Suggest removing a subsumed rule only if the rule that
subsumes it stays as is.

Rules in the **Identical rules** table keep exactly the same items as the rule
in their **Identical to** column. Label them **Identical to** \[rule\], not
**Subsumed by**. If one of the identical rules comes from a library or AGP
defaults, it stays. So recommend removing the app's copy. If all of them are in
the app's own files, keep one and remove the others.