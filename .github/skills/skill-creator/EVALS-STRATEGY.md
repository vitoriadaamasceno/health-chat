# Evals Strategy for Skill Creator

**Decision Date**: 2026-03-19  
**Status**: MVP (Minimum Viable Product)  
**Reviewed By**: Copilot + Team

---

## 📋 Executive Summary

This document clarifies the evaluation strategy for newly created and updated skills in this repository. The **official decision is MVP-first**: lightweight test cases with manual validation, progressing to full-featured benchmark only when scaling demands justify the complexity.

---

## 🎯 Two Strategies Evaluated

### Strategy 1: MVP (Current)

**Scope**:
- 3–5 realistic test prompts per skill
- Manual validation by user after skill creation
- JSON file: `evals/evals.json` with simple schema
- No parallel agentes, no benchmark analysis

**Pros**:
- Low barrier to entry; skills can launch faster
- Easier to maintain; rules are explicit, not emergent
- Sufficient for skills with deterministic output (SKILL.md, file transformations, workflows)

**Cons**:
- Manual validation doesn't scale to 10+ skills
- No quantitative metrics on when skill disparity increases
- Regression detection is ad-hoc

**Effort**: ~1 hour per new skill | **Maintenance**: ~30 min per 2 weeks

### Strategy 2: Full (Planned Future)

**Scope**:
- 10–20 parameterized prompts per skill
- Parallel evaluation: skill version vs baseline (previous/none)
- Quantitative assertions: accuracy, latency, token efficiency
- Subagentes: `analyzer`, `comparator`, `grader`
- Dashboard: skill performance over time

**Pros**:
- Statistical confidence in skill quality
- Automatic regression detection
- Supports repository-wide skill benchmarking

**Cons**:
- **3 subagentes not yet implemented**; referenced in README.md but no `.agents/` directory exists
- Requires 15–20 hours initial setup
- Maintenance overhead: ~4 hours per week per skill

**Effort**: ~20 hours initial | **Maintenance**: ~4 hours/week per 5 skills

---

## ✅ Decision: MVP Now, Full Later

### Rationale

1. **MVP is sufficient today** because:
   - Only 4 skills exist; all are specialized (governance, instruction-finder, napkin, skill-creator)
   - Output is mostly deterministic: file edits, recommendations, structure validation
   - User feedback loop is immediate (no need for background benchmark)

2. **Full becomes viable when**:
   - 10+ skills exist
   - Skills have probabilistic output (summaries, refactoring suggestions, creative patterns)
   - Regression would block critical workflows

3. **Avoiding over-engineering**:
   - Full evals system was designed but not launched
   - Risk: complexity debt without ROI
   - MVP removes this risk while keeping door open

### MVP Specification

#### When Eval Is Required
- New skill created from scratch
- Existing skill significantly modified (>30% of logic)
- Skill description changed (affects triggering)
- User explicitly requests re-evaluation

#### When Eval Is Optional
- Documentation-only updates
- No logic changes
- Bug fixes that preserve intent

#### Eval Checklist for MVP

Before publishing a skill:

```markdown
- [ ] Created `evals/evals.json` with 3–5 realistic test prompts
- [ ] Tested skill with each prompt; documented observed behavior
- [ ] Validated: no false positives or missed triggers
- [ ] If subjective output: shared with team for manual review
- [ ] Updated skill SKILL.md with "Last Evaluated" date
```

#### evals.json Schema (MVP)

```json
{
  "name": "skill-name",
  "version": "1.0.0",
  "evaluated-date": "2026-03-19",
  "evals": [
    {
      "id": "eval-1",
      "prompt": "User query or context here",
      "expected-behavior": "What the skill should do",
      "notes": "Optional: special conditions"
    }
  ]
}
```

---

## 🛣️ Migration Path: MVP → Full

When does the team decide to launch Full evals?

**Trigger**: 
- [ ] 10+ skills in active use
- [ ] Regression detected in 2+ skills
- [ ] Skill update latency causing user friction (waiting for manual eval)

**Steps to Launch Full**:
1. Implement 3 subagentes: `analyzer.md`, `comparator.md`, `grader.md`
2. Create eval job template and GitHub Actions workflow
3. Define quantitative assertions per skill type
4. Run 2-week pilot with 3 skills
5. Transition MVP skills sequentially

---

## 📝 Documentation Updates Needed

- [ ] Update `.github/skills/README.md`: clarify skill-creator is MVP-driven
- [ ] Update `.github/skills/skill-creator/SKILL.md`: remove references to parallel agents (`analyzer`, `comparator`, `grader` do not yet exist)
- [ ] Create `.github/skills/skill-creator/evals/README.md`: MVP workflow
- [ ] Add section to `AGENTS.md`: "Skill Evaluation Contract"

---

## 🔗 References

- Parent: [.github/skills/README.md](../README.md)
- Implementation: [skill-creator SKILL.md](./SKILL.md)
- Issue tracker: [#497 feat(skill-creator)](https://github.com/casas-bahia-banqi/cdc-btg/pull/497)
- Napkin reference: [.napkin/napkin.md](../../.napkin/napkin.md)

---

## ⏰ Review Schedule

This decision will be **re-evaluated quarterly**:
- **2026-06-19**: Check skill count, regression reports, team feedback
- **2026-09-19**: Assess scaling needs; decide Full launch vs extend MVP
- **2026-12-19**: Annual review; incorporate learnings

Last reviewed: **2026-03-19**
