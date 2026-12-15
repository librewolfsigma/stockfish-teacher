// Main generator: Hooking the Learner — engagement analysis for stockfish-teacher.
const {
  Document, Packer, Paragraph, TextRun, SectionType, NumberFormat, TableOfContents,
  PageBreak, AlignmentType, fs, P, BODY, FONT,
  buildCoverR1, h1, h2, body, t, b, quote, tableTitle, dataTable, pageNumFooter, docHeader,
} = require("/home/z/my-project/scripts/hook_report_lib.js");

const pgSize = { width: 11906, height: 16838 };
const pgMargin = { top: 1440, bottom: 1440, left: 1701, right: 1417 };

// ───────────────────────── body content ─────────────────────────
const bodyChildren = [];

// 1. Executive summary
bodyChildren.push(h1("1. Executive Summary"));
bodyChildren.push(body([
  t("This report answers the request to \u201Clearn from\u201D a supplied video transcript on the premise that it shows how GothamChess hooks viewers and teaches chess. The premise needed one correction first: the transcript is a commentary-channel drama video (a reaction compilation about a creator controversy, with sponsor reads), not a chess lesson \u2014 its only chess content is one throwaway joke. What the transcript does contain, in concentrated form, is the engagement machinery that modern chess YouTube runs on: a cold-open hook, escalating stakes, a mid-video reversal, direct second-person address, proof-by-showing, and a comments-loop call to action."),
]));
bodyChildren.push(body([
  t("Nine transferable mechanics were extracted from the transcript and cross-checked against a published interview with International Master Levy Rozman (GothamChess), whose stated core skill is not explanation itself but making the audience care. The report maps those mechanics onto the stockfish-teacher project \u2014 its review entries, explanation pipeline, pattern report and training plan \u2014 as nine concrete presentation changes, each of which can be implemented without weakening the project's central discipline: every printed claim must be a verified Fact that replays on a real board. The transcript itself supplies the cautionary tale for why that discipline must not be traded for drama: its central allegation, presented as certain to millions of viewers, is declared fabricated inside the same video."),
]));
bodyChildren.push(body([
  t("The headline recommendation: keep the verification engine exactly as it is, and change only the presentation order and tone \u2014 hook first, stakes quantified from engine lines, one idea per entry, coach tone instead of judge tone. A concrete feature round (four changes, test-first) is proposed in Section 8. No project code was modified for this analysis."),
]));

// 2. Background, objectives, scope
bodyChildren.push(h1("2. Background, Objectives and Scope"));
bodyChildren.push(body([
  t("The stockfish-teacher project analyses a user's games with Stockfish and Maia, classifies every move, and produces explanations, a cross-game pattern report and a fifteen-minute training plan. Its defining design rule, recorded in the documentation of the Fact data structure, is that \u201Cnothing is ever printed that the code cannot demonstrate on a real board\u201D: explanations are assembled from detector-verified facts whose evidence sequences replay legally. Recent audit rounds strengthened exactly that layer \u2014 legal recaptures, reach-probe forks, danger-side semantics \u2014 so the accuracy foundation is solid. What the user asked for next is the missing half of the coaching experience: engagement."),
]));
bodyChildren.push(body([
  t("Three objectives follow from the request. First, extract the audience-hooking techniques from the supplied transcript, separating what is genuinely transferable from what is an artifact of drama content. Second, compare them with the documented approach of GothamChess, the most-watched chess educator on YouTube, whose format the user explicitly named. Third, convert both into concrete, testable changes to the teacher's written output \u2014 templates, entry ordering, summary structure, pattern report and plan \u2014 while stating explicitly what must not be copied. The scope is analysis and recommendations only: this report changes no source files, and the proposed implementation is deferred to a feature round so that the project's test-first, no-features fix discipline stays intact."),
]));

// 3. Sources and method
bodyChildren.push(h1("3. Sources and Method"));
bodyChildren.push(body([
  t("Three source groups were used. The primary form source is the transcript supplied by the user: a commentary video that stitches together reaction clips from several creators about a controversy in which a large commentary channel alleged that an independent game developer had generated prohibited material for his game; later in the same video, other creators demonstrate that the central allegation was false and that the imagery was a pre-made, uncensored asset purchased from a marketplace. The second source is a Chess.com interview with Levy Rozman from June 2023, opened and read for this report, which documents his production method in his own words. The third source is the stockfish-teacher codebase itself \u2014 explain.py, templates.py, patterns.py, plan.py and the Fact contract in types.py \u2014 read to ground every recommendation in a real component."),
]));
bodyChildren.push(body([
  t("The method was three steps. Each distinct persuasion device in the transcript was catalogued together with the exact line that evidences it (Appendix A). Each device was then filtered by one question: can this be used while every printed sentence remains a verified, replayable fact? Devices that cannot \u2014 unverified accusation, outrage escalation, certainty inflation \u2014 were kept as explicit anti-patterns. Finally, the surviving devices were mapped onto specific components and functions of the project, with the implementation point named for each (Section 7)."),
]));

// 4. Premise check
bodyChildren.push(h1("4. Premise Check: What the Transcript Actually Is"));
bodyChildren.push(body([
  t("Honesty requires stating this plainly: the transcript is not a GothamChess video and does not teach chess. It is a commentary-channel production about an internet dispute \u2014 a narrator sampling other creators' reaction clips, joking in between, running a legal-claim advertisement, and closing by asking the audience for their opinion. The chess content amounts to a single pun (a creator \u201Cblundered his rook\u201D, answered by a screaming clip and \u201CDamn it, I'm black\u201D). Anyone studying it to learn how chess is taught will learn nothing about chess itself."),
]));
bodyChildren.push(body([
  t("What the transcript unintentionally demonstrates is why the subject matter of a video is almost irrelevant to its retention machinery. The same devices that hold viewers through a drama video \u2014 cold open, stakes, reversal, direct address, proof, loop \u2014 are the devices GothamChess uses to hold viewers through a fifty-move game. The transcript is therefore a clean specimen of the delivery layer, stripped of the chess, and it ends with a moral that lands squarely on this project: the video's central claim, amplified to millions, is refuted inside the same runtime, and the narrator concedes he would have repeated it too. Verification before printing is not just an engineering rule here; it is the difference between coaching and the video's failure mode."),
]));

// 5. Core findings
bodyChildren.push(h1("5. Core Findings: Nine Engagement Mechanics That Transfer"));
bodyChildren.push(body([
  t("Five grouped findings below cover the nine mechanics; Appendix A indexes each to its evidencing line. Quotes are kept to framing lines rather than the dispute's substance, and every quotation describes form, not the allegations themselves."),
]));

bodyChildren.push(h2("5.1 The hook architecture: cold open, quantified stakes, in medias res"));
bodyChildren.push(body([
  t("The video opens with no setup, no introduction of the participants, and no title card in the transcript flow: it drops the audience into the most inflammatory moment available."),
]));
bodyChildren.push(quote("I'm over a massive day for the unemployed.", "transcript, opening line"));
bodyChildren.push(body([
  t("Within the first minute the narrator quantifies the stakes \u2014 the disputed video was \u201Cseen by 3 million people\u201D \u2014 and promises escalation (\u201CI'm getting kind of hyped right now\u201D). The lesson generalises: the audience decides in seconds whether a piece of content is for them, and the decision is made on the most concrete, most emotional verifiable fact available, not on background. Numbers \u2014 three million, ten dollars, one strike \u2014 do the work of adjectives."),
]));

bodyChildren.push(h2("5.2 The reversal: a second hook at the midpoint"));
bodyChildren.push(body([
  t("Roughly halfway through, the video detonates its own premise:"),
]));
bodyChildren.push(quote("It never happened. It's a made-up tale. It's a total fabrication. It never happened.", "transcript"));
bodyChildren.push(body([
  t("This is a retention structure, not just a correction: the audience that came for the outrage stays for the reversal. The three-beat rhythm (claim, escalation, reversal) is reusable in game review \u2014 a review of one's own game is itself a reversal structure, because the player's belief about what happened is wrong in specific, demonstrable ways. The engine's job is to supply the exact moment the story turns: the move where the evaluation collapses. Presented cold, that swing is the strongest hook the product owns."),
]));

bodyChildren.push(h2("5.3 Voice: second person, in-group familiarity, self-deprecation"));
bodyChildren.push(body([
  t("The narration speaks as \u201Cyou\u201D and \u201Cwe\u201D throughout, leans on shared references the audience already knows, and \u2014 the most transferable device \u2014 disarms with self-deprecation rather than positioning itself above the people it covers:"),
]));
bodyChildren.push(quote("my dumb ass would have probably made a video on this without doing any research as well", "transcript"));
bodyChildren.push(body([
  t("Rozman describes the same mechanism from the educator's side: viewers stay because \u201Cthey see a familiar face, a fun voice, a series of jokes, a certain type of content\u201D. For a coaching product the mapping is direct: the reader of a game review is the person who blundered, and the tone with which the product addresses that blunder decides whether the reader keeps reading. Error-normalising voice (everyone hangs pieces; here is the guard) retains; shame does not."),
]));

bodyChildren.push(h2("5.4 Proof-by-showing \u2014 and its failure mode"));
bodyChildren.push(body([
  t("The video's most confident moment is built on showing: \u201CPrepare yourself because I'm about to show it to you uncensored.\u201D Showing evidence is what makes an audience believe a claim. But the same video proves the failure mode of showing without verifying: the imagery that \u201Cproved\u201D the allegation was a stock asset, shipped uncensored, made by a third-party artist \u2014 the person showing it misread what he was showing. One of the reacting creators applies the correct epistemic rule:"),
]));
bodyChildren.push(quote("if you think there's a chance of you coming across that stuff even, stop. That's where you stop. Go no further. Report.", "transcript"));
bodyChildren.push(body([
  t("And another offers the two-hypotheses framing that keeps a critic honest \u2014 malicious, or simply lazy research \u2014 concluding \u201Chonestly, it might be the latter, who knows?\u201D The transferable rule for the teacher project: every dramatic sentence must point at something the reader can check \u2014 a board, a move sequence, a replayable position. The project already enforces this through Fact evidence and replay; the presentation layer must never promise more certainty than the evidence carries."),
]));

bodyChildren.push(h2("5.5 The loop: callbacks, open question, call to action"));
bodyChildren.push(body([
  t("The video closes by handing the question back to the audience (\u201Clet me know what you guys think down in the comments\u201D) and naming its own interest in doing so. The loop \u2014 consume, react, return \u2014 is what turns one view into a habit. The coaching equivalent already exists in skeleton form: the training plan ends with \u201Cplay one focused game\u201D, and drill suggestions name the exact command to run. What is missing is the narrative connective tissue that makes the reader want to run it."),
]));

// 6. GothamChess formula
bodyChildren.push(h1("6. The GothamChess Teaching Formula"));
bodyChildren.push(body([
  t("The published interview corroborates the parts of the formula that matter here. Rozman credits an organising habit \u2014 \u201Cif there are ten moving parts to a situation, my brain just organizes them\u201D, ordering material \u201Cfirst, second, and third\u201D before delivering it \u2014 and perspective-taking: \u201Cunderstanding the way other people perceive things\u201D. His own summary of the differentiator is the most useful sentence in the interview for this project:"),
]));
bodyChildren.push(quote("I think I make people care, which is infinitely more important!", "Levy Rozman, Chess.com interview, June 2023"));
bodyChildren.push(body([
  t("He frames his YouTube output as entertainment-first consumption (\u201Cfor 20 minutes while they eat lunch\u201D, roughly thirty minutes, high energy), and stresses breaking details down \u2014 \u201Ctake a bunch of details and then break them down\u201D. From the channel's widely known format \u2014 stated here as general knowledge of the channel rather than as a sourced fact \u2014 the teaching pattern is: open on the single most dramatic moment of the game rather than move one; narrate pieces as characters with stakes; build suspense to the critical move and let the audience guess; name the pattern so it becomes retrievable; end with the lesson, one idea per game. The interview supports the underlying claims: one idea, organised, delivered to make the audience care."),
]));
bodyChildren.push(body([
  t("Synthesising the transcript mechanics with this formula produces the target voice for stockfish-teacher: a coach who opens with the one moment that matters, quantifies the stakes, tells the reader what the position felt like, names the recurring pattern, normalises the mistake, and hands back a single focused next step \u2014 while remaining incapable of printing an unverified claim, which is the one behaviour this genre must never import."),
]));

// 7. Application
bodyChildren.push(h1("7. Applying the Formula to stockfish-teacher"));
bodyChildren.push(h2("7.1 The nine changes at a glance"));
bodyChildren.push(body([
  t("Every change below is a presentation change. None of them adds a claim the detectors do not already verify; the right-hand column names the guard that keeps the verified-fact contract intact. Implementation points are the functions the project already has."),
]));
bodyChildren.push(tableTitle("Table 1: Recommended presentation changes and their verification guards"));
bodyChildren.push(dataTable(
  ["#", "Change", "Where", "Verified-fact guard"],
  [
    ["1", "Cold open: summary leads with the single most instructive verified moment of the game", "summary builder in explain.py", "headline drawn only from existing Facts and mate flags"],
    ["2", "Hook order: each weak-move entry leads with its strongest fact, not the classification label", "entry rendering, what_happened", "reorders existing dangers; no new claims"],
    ["3", "Stakes sentences: quantify what the engine line costs, concretely", "why_it_matters + LineEval", "numbers come from the already-computed evaluation"],
    ["4", "One idea per entry: one lesson, one fact quoted, one guard", "render_fact selection", "dangers list stays capped at two"],
    ["5", "Coach tone: normalise the error, name the pattern, hand over the drill", "templates.py wording", "no shame language; pattern name = Fact kind"],
    ["6", "Story arc in the pattern report: counts become a narrative", "patterns.py pattern_report", "each claim still carries its replayable FEN example"],
    ["7", "Plan cold open: state the day's single teaching idea first", "plan.py plan_text", "idea is the top verified pattern"],
    ["8", "Closing loop: end every review with the next concrete action as an invitation", "review render tail", "commands unchanged, phrasing only"],
    ["9", "Familiar voice: consistent second person, present tense", "templates.py", "reader perspective already implemented for material facts"],
  ],
  [6, 34, 28, 32],
));
bodyChildren.push(h2("7.2 The two highest-leverage changes"));
bodyChildren.push(body([
  t("The cold open is the single highest-leverage change. Today a review summary reports coverage and counts; the reader meets the most dramatic moment wherever the move list happens to put it. A headline builder that selects the strongest verified moment \u2014 a missed mate, a walked-into mate, the largest evaluation collapse \u2014 and opens the report with it converts the document from a table into a story in one move, and it can only ever quote facts the detectors already produced. The second is stakes quantification: \u201Cwhy it matters\u201D should say what the engine line costs \u2014 losing the rook for nothing within four moves, a collapse from level to minus three \u2014 using numbers the analysis already computed, so the sentence carries emotional weight without inventing anything."),
]));
bodyChildren.push(h2("7.3 What must not be copied"));
bodyChildren.push(body([
  t("Four devices in the transcript are anti-patterns for a coaching product. Unverified certainty: the central allegation shows how far a confident claim travels before anyone checks it \u2014 the project's claims gate exists precisely to prevent this. Outrage framing: the product's reader made the mistake being discussed; outrage at the reader is the fastest way to lose them. Shame: the narrator's self-deprecation works because it lowers the speaker; the coach must lower themselves, never the reader. Manufactured cliffhangers inside a document: a report is read in one sitting, so withholding is friction, not retention \u2014 the only legitimate suspense is the position's own (\u201Cfind the better move before reading on\u201D, which the drill module already does)."),
]));

// 8. Conclusions
bodyChildren.push(h1("8. Conclusions and a Proposed Feature Round"));
bodyChildren.push(body([
  t("The transferable core of both sources is a presentation layer, not a content layer: hook first, stakes quantified, one idea at a time, coach voice, closed loop \u2014 over a verification engine that never lies. The project has already spent several fix rounds making the verification engine trustworthy; the engagement layer is the next marginal gain, and it is cheap because it only reorders and re-voices facts that already exist."),
]));
bodyChildren.push(body([
  t("A concrete feature round is proposed, in priority order, each item test-first like the fix rounds: (1) a headline builder in explain.py that selects the strongest verified moment and opens the summary with it; (2) stakes sentences in templates.py driven by LineEval numbers for weak-move entries; (3) a tone pass on templates \u2014 error-normalising coach voice, one idea per entry; (4) the pattern-report arc sentence and the plan's cold-open idea line. Each item is small, independently testable, and covered by the existing claims gate, which will keep demanding cited, replayable output. Nothing in this report modified project code; implementing items 1\u20134 is a feature round and awaits the maintainer's go-ahead."),
]));

// Appendix A
bodyChildren.push(h1("Appendix A: Transcript Evidence Index"));
bodyChildren.push(body([
  t("Each mechanic is indexed to its evidencing line from the supplied transcript. Quotations are verbatim; brackets mark nothing \u2014 the lines are quoted as supplied."),
]));
bodyChildren.push(tableTitle("Table 2: Mechanic to evidence mapping"));
bodyChildren.push(dataTable(
  ["Mechanic", "Evidencing line (verbatim)"],
  [
    ["Cold open, no setup", "I'm over a massive day for the unemployed."],
    ["Quantified stakes", "a video seen by 3 million people"],
    ["Escalation tease", "I pause, dude. I'm getting kind of hyped right now."],
    ["Proof-by-showing", "Prepare yourself because I'm about to show it to you uncensored."],
    ["Midpoint reversal", "It never happened. It's a made-up tale. It's a total fabrication."],
    ["Epistemic stop rule", "That's where you stop. Go no further. Report."],
    ["Two-hypotheses framing", "One, he's malicious ... or two, he found this on Twitter or Reddit and didn't really bother doing any of the research"],
    ["Self-deprecation", "my dumb ass would have probably made a video on this without doing any research as well"],
    ["Chess callback (only chess in the video)", "he essentially blundered his rook \u2014 The rook!"],
    ["Closing loop", "let me know what you guys think down in the comments"],
  ],
  [34, 66],
));

// Appendix B
bodyChildren.push(h1("Appendix B: Sources"));
bodyChildren.push(body([
  t("Two sources were consulted and are cited verbatim in this report. First, the transcript supplied by the user (commentary video; creator reaction compilation; received 5 December 2026). Second: \u201CLife As The Internet's Chess Teacher: An Interview With IM Levy Rozman\u201D, Chess.com, 6 June 2023 (www.chess.com/article/view/creator-of-the-month-gothamchess), opened and read for this analysis; all quotations attributed to Rozman come from that interview. General characterisations of the GothamChess channel format (dramatic-moment openings, one idea per game) are stated as widely known channel practice, not as sourced claims. Claims about the stockfish-teacher codebase (Fact contract, entry rendering, pattern report, plan structure) are from the repository as of commit ca007de."),
]));

// ───────────────────────── document assembly ─────────────────────────
const doc = new Document({
  styles: { default: { document: {
    run: { font: FONT, size: 24, color: BODY },
    paragraph: { spacing: { line: 312 } },
  } } },
  sections: [
    { // Section 1: cover — no page number, no footer
      properties: { page: { size: pgSize, margin: { top: 0, bottom: 0, left: 0, right: 0 } } },
      children: buildCoverR1({
        title: "Hooking the Learner",
        subtitle: "Engagement lessons from chess YouTube, applied to the stockfish-teacher project",
        englishLabel: "CONTENT STRATEGY ANALYSIS",
        metaLines: [
          "Prepared for: maintainer of the stockfish-teacher project",
          "Basis: supplied commentary-video transcript + Chess.com Rozman interview",
          "Date: 5 December 2026",
        ],
        footerLeft: "stockfish-teacher",
        footerRight: "December 2026",
        palette: P,
      }),
    },
    { // Section 2: front matter — TOC, Roman numerals
      properties: {
        type: SectionType.NEXT_PAGE,
        page: { size: pgSize, margin: pgMargin,
                pageNumbers: { start: 1, formatType: NumberFormat.UPPER_ROMAN } },
      },
      footers: { default: pageNumFooter() },
      children: [
        new Paragraph({
          alignment: AlignmentType.CENTER, spacing: { before: 480, after: 360 },
          children: [new TextRun({ text: "Table of Contents", bold: true, size: 32, font: FONT })],
        }),
        new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2" }),
        new Paragraph({
          spacing: { before: 200 },
          children: [new TextRun({
            text: "Note: This Table of Contents is generated via field codes. To ensure page number accuracy after editing, please right-click the TOC and select \"Update Field.\"",
            italics: true, size: 18, color: "888888", font: FONT })],
        }),
        // no trailing PageBreak: the body starts in its own NEXT_PAGE
        // section, and PageBreak + section break would render a blank page
      ],
    },
    { // Section 3: body — Arabic numerals from 1
      properties: {
        type: SectionType.NEXT_PAGE,
        page: { size: pgSize, margin: pgMargin,
                pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } },
      },
      headers: { default: docHeader() },
      footers: { default: pageNumFooter() },
      children: bodyChildren,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync("/home/z/my-project/download/Hooking-the-Learner_engagement-analysis.docx", buf);
  console.log("written", buf.length, "bytes");
});
