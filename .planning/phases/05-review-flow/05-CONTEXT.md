# Phase 5: Review Flow - Context

**Gathered:** 2026-02-26
**Status:** Ready for planning

<domain>
## Phase Boundary

After the LLM rewrites the CV (Phase 4), the bot delivers the full draft and guides the user through section-by-section review. Each section can be approved as-is or revised with free-text feedback. Users can also discard the entire draft and restart the rewrite. All review progress persists in the database so a bot restart does not lose work.

</domain>

<decisions>
## Implementation Decisions

### Section presentation
- Fixed 4-section structure: Summary, Work Experience, Skills, Education
- Bot sends each section as a message, then asks "Approve or revise?"
- Section header shown: e.g. "Section 2/4: Work Experience"
- After all sections approved: bot announces "Review complete" and transitions to Phase 6 (PDF delivery)

### Revision loop behavior
- User provides free-text feedback on a section → bot rewrites ONLY that section and re-presents it
- Unlimited revision rounds per section — no artificial cap
- Bot does NOT explain what changed; it just shows the new version
- After every rewrite, the same "Approve or revise?" prompt is shown (consistent flow)

### Discard & restart flow
- Triggered via explicit command: `/restart` or `/discard`
- Bot asks for confirmation: "Are you sure? This will discard the current draft."
- After confirmation, bot asks: "Any new instructions for the rewrite?" (optional)
- Preserved on restart: master CV + job description
- Wiped on restart: the rewritten draft only

### State persistence
- Full review progress stored in the database: which sections are approved, current section index, the rewritten draft text
- `/start` command mid-review: bot detects in-progress review and offers "Resume" or "Discard and start over"
- On resume: bot shows progress summary — e.g. "You approved 2/4 sections. Resuming at Work Experience."

### Claude's Discretion
- Exact database schema for storing section approval state
- FSM state design for the review loop
- Exact wording of bot messages (section prompts, confirmations, resume summary)
- How rewritten CV sections are parsed/split from the full draft text

</decisions>

<specifics>
## Specific Ideas

- No specific UX references mentioned — standard Telegram messaging patterns are fine
- The rewritten CV delivered at start of review is the full text (already sent as a document in Phase 4); section review operates on its parts

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 05-review-flow*
*Context gathered: 2026-02-26*
