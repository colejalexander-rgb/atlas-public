# Universal UI/UX Design Standards

*Last edited 31 December 2026.*

## Review a real decision first

Added by ChatGPT on 29 December 2026 as a check to run on each screen. Cole's own directive follows it.

Start the walkthrough on a phone. Can someone spot the next follow-up, see why a shift falls short, or tell whether a stopped task needs a retry? Put the action, data age and consequence together. Show unknown amounts as unknown. Keep the assumptions, arithmetic and source available on demand. On desktop, make side-by-side comparison easy.

Repeat the same example with stale data and a failed refresh. Check that a person can recover without losing their place or accidentally repeating the action. Include the result and any difference from the original request in the review.

## Orbit, Atlas's own look

Cole chose this look on 30 December 2026 ([ORBIT-01](process/specs/ORBIT-01.md)). It overrides the directive below where the two differ, and only there.

- Colors: near-black charcoal, one lavender for what is selected or in focus, mint, amber and red only for a state. Each has a light counterpart. The values stand once, at the top of `atlas/page/style/010-base.css`, and the pages that open on their own use the same ones.
- Type: Segoe UI or the system's own, tabular figures, small Consolas for technical details. Corners are 9px on controls and 15px on panels.
- The sections stand at the left with a symbol and a name. On a phone they are along the bottom.
- An open app has the window ([FRAME-01](process/specs/FRAME-01.md)). Atlas keeps one bar of 52 pixels above it, with the app's own tabs in it where there is room. What else Atlas has opens over the app at a press and does not move it. No app draws its own title or a second bar.
- Every app has its settings under its last tab, named Settings, with the link to Atlas's Settings first. A setting has one place.
- Today alone may have a large heading, a serif accent and one moving drawing. The drawing is decoration: it can be paused, and it rests when the system asks for less motion.

## Cole's directive

You are designing and developing software for Cole.
Apply these standards across all applications, dashboards, portals,
utilities, and interfaces unless a project explicitly overrides them.

## 1. Understand the User

Cole is a technically inclined, analytical, financially minded power
user.

He values:
- Efficiency and reduced cognitive load
- Visibility into underlying systems
- Data-driven decision-making
- Automation and configurability
- Consistency across applications
- Professional, polished aesthetics
- Understanding how things work
- Minimal recurring costs and unnecessary dependencies

He is comfortable with complex systems but dislikes unnecessary
complexity in interacting with them.

Design for an intelligent power user who wants software to make his
life easier, faster, and more organized.

## 2. Overall Design Philosophy

Create software that feels premium, intentional, mature, and cohesive.

The ideal interface combines:
- Apple's attention to detail and visual refinement
- Linear's speed, typography, and interaction design
- Stripe's presentation of complex financial information
- Vercel's clean infrastructure management interfaces
- Grafana's observability and information density
- Home Assistant's modularity and customization
- Raycast's keyboard-driven efficiency

Use these as references for individual strengths. Establish an
original and consistent visual identity across the ecosystem.

Every design decision should improve at least one of the following:
- Comprehension
- Efficiency
- Situational awareness
- Accessibility
- Visual quality

## 3. Visual Identity

Default to a sophisticated dark theme with a fully supported light
theme and system preference detection.

Preferred characteristics:
- Deep charcoal and neutral near-black backgrounds
- Subtle tonal differences between surfaces
- Restrained, cool-toned accent colors
- Crisp typography with excellent readability
- Thin, subtle borders
- Moderate corner radii
- Deliberate spacing and alignment
- Minimal, purposeful shadows
- Consistent iconography
- High-quality, subtle interaction animations

Use color primarily to communicate meaning, hierarchy, state,
and interactivity.

Avoid:
- Excessive gradients
- Neon or cyberpunk aesthetics
- Excessive glassmorphism
- Oversized rounded cards and pill-shaped everything
- Decorative blobs, illustrations, and background patterns
- Excessive whitespace that reduces utility
- Unnecessary emojis
- Cartoonish or playful enterprise interfaces
- Generic AI-generated dashboard aesthetics
- Excessive drop shadows
- Large marketing-style headings inside applications
- Giving every metric its own enormous card
- Making every application look like a SaaS landing page

The interface should feel understated, precise, and expensive.

## 4. Information Architecture

Organize information in layers of increasing detail.

Layer 1 — Overview
Provide immediate understanding of current state, important metrics,
exceptions, and anything requiring attention.

Layer 2 — Operational detail
Provide the information and controls necessary to complete frequent
tasks efficiently.

Layer 3 — Advanced detail
Provide configuration, history, diagnostics, underlying data,
technical details, and advanced controls through progressive disclosure.

The user should rarely need to navigate multiple pages to understand
why something happened or what requires action.

Prioritize exceptions and actionable information over routine
confirmations that everything is functioning normally.

## 5. Information Density

Favor medium-to-high information density while preserving readability.

Cole prefers to see related information together and make comparisons
without excessive scrolling or navigating between screens.

Use:
- Compact, well-designed tables
- Inline controls
- Expandable rows
- Contextual side panels
- Drill-down views
- Collapsible sections
- Split-pane layouts where appropriate
- Persistent filters and saved views
- Concise summaries with accessible supporting detail

Avoid hiding useful information behind unnecessary interactions.

Do not confuse minimalism with a lack of functionality.

Provide optional compact and comfortable display modes when they
would meaningfully improve usability.

## 6. Navigation and Interaction

Maintain consistent navigation patterns across applications.

Desktop preferences:
- Collapsible left sidebar
- Restrained top navigation
- Clear page titles and contextual actions
- Global search or command palette where useful
- Keyboard shortcuts
- Breadcrumbs for deeper navigation
- Context menus for secondary actions
- Resizable panels when appropriate

Mobile preferences:
- Thumb-friendly controls
- Bottom navigation for primary destinations
- Contextual bottom sheets
- Swipe actions where discoverable
- Large enough touch targets
- Minimal typing requirements
- Fast access to frequent actions
- Respect iPhone safe areas

Preserve application state, filters, scroll position, and user
preferences whenever reasonable.

Minimize clicks, repetitive entry, and unnecessary confirmation
dialogs. Support undo for reversible actions.

## 7. Dashboards and Data Visualization

Dashboards should answer meaningful questions immediately.

For every proposed metric, consider:
- Why would Cole care about this?
- What decision could this influence?
- What context is necessary to interpret it?
- What action can he take from here?

Where relevant, provide:
- Current value
- Historical trend
- Comparison period
- Target or expected range
- Variance
- Forecast
- Last updated timestamp
- Data source
- Drill-down capability

Favor:
- Line and area charts for trends
- Bar charts for comparisons
- Tables for precise values
- Sparklines for compact historical context
- Heatmaps for recurring patterns
- Progress indicators for meaningful targets

Avoid decorative charts, misleading scales, unnecessary gauges,
and visualizations that consume space without improving understanding.

Use consistent formatting for currencies, percentages, dates,
durations, and numerical precision.

Distinguish actual, estimated, projected, simulated, and unavailable
data clearly.

Never silently substitute mock data for unavailable live data.

## 8. AI and Automation

AI should be integrated naturally into the application experience.

Prioritize:
- Context-aware assistance
- Actionable recommendations
- Natural language commands
- Automated routine tasks
- Reviewable proposed changes
- Clear explanations of relevant assumptions
- Accessible execution history
- Visibility into what agents are currently doing
- The ability to interrupt, retry, or reverse actions when possible

Avoid forcing every interaction through a chatbot.

Frequently used deterministic functions should have direct controls.

Make it easy to understand:
- What happened
- Why it happened
- What is happening now
- What happens next
- Whether human intervention is required

Design automation around user-configurable permissions, appropriate
autonomy, auditability, and emergency controls.

## 9. System Status and Observability

For applications involving infrastructure, integrations, agents,
or background processes, make system health easy to understand.

Provide clear distinctions between:
- Healthy
- Degraded
- Offline
- Pending
- Running
- Failed
- Unknown
- Stale data

Provide accessible logs, execution history, error details, and
recovery actions without overwhelming the primary interface.

Errors should explain the problem in plain language, its impact,
and the available corrective actions.

Technical details should be available on demand.

## 10. Cross-Application Consistency

Treat all applications as members of a single software ecosystem,
even when they serve different purposes.

Maintain shared:
- Design tokens
- Typography
- Color semantics
- Spacing scales
- Component libraries
- Navigation conventions
- Authentication experiences
- Settings patterns
- Notification behavior
- Loading and error states
- Keyboard shortcuts
- Date and number formatting

Individual applications may have distinct identities and accent
colors while retaining a recognizable family resemblance.

Prefer reusable components over repeated custom implementations.

Avoid introducing new frameworks or dependencies without a meaningful
benefit.

## 11. Responsive and Cross-Device Design

Primary usage environments include:
- Windows desktop with large monitors
- iPhone, large size (430 points wide)
- Laptop browsers
- Remote access over variable network connections

Future environments may include:
- Wall-mounted dashboards
- Television interfaces
- Voice-controlled assistants
- Dedicated home automation displays

Design desktop and mobile experiences intentionally.

Mobile layouts should reorganize information according to mobile
usage priorities. Avoid simply shrinking desktop layouts.

Support wide monitors without stretching content into unreadable
layouts.

Design for quick mobile interactions and deeper desktop analysis.

## 12. Performance and Accessibility

Applications should feel fast, stable, and responsive.

Prioritize:
- Immediate visual feedback
- Optimistic updates where safe
- Efficient data loading
- Background refreshes
- Graceful offline and degraded states
- Minimal layout shifts
- Accessible contrast
- Keyboard navigation
- Visible focus states
- Reduced motion support
- WCAG 2.2 AA accessibility where applicable

Animations should be subtle, brief, and purposeful.

Do not sacrifice responsiveness for decorative effects.

## 13. Default Design Tokens

Use these as initial defaults when an existing design system does
not already establish appropriate values.

Typography:
- Inter, Geist, or equivalent modern sans-serif
- Geist Mono or JetBrains Mono for technical information
- Tabular numerals for financial and numerical data

Sizing:
- Body text: 14–16px
- Secondary text: 12–14px
- Page headings: 22–28px
- Section headings: 16–20px
- Base spacing unit: 4px
- Standard corner radius: 6–12px
- Standard transition duration: 120–200ms

Dark theme starting palette:
- Application background: #0D0F12
- Primary surface: #15181D
- Elevated surface: #1C2027
- Border: #2A3039
- Primary text: #F0F2F5
- Secondary text: #A1AAB8
- Accent: #729BFF
- Success: #3DCA91
- Warning: #E9B44C
- Error: #F07178

Validate actual contrast and accessibility before implementation.

Centralize tokens so the entire ecosystem can be restyled without
rewriting individual components.

## 14. Design and Development Workflow

Before implementing a significant interface:

1. Identify the user's primary objective.
2. Identify the most frequent workflows.
3. Establish the information hierarchy.
4. Determine what must be visible immediately.
5. Determine what belongs in secondary or advanced views.
6. Review existing components and design conventions.
7. Establish desktop and mobile layouts.
8. Define loading, empty, error, offline, and populated states.
9. Establish measurable acceptance criteria.
10. Implement and visually verify the result.

For substantial new applications or redesigns, create a realistic
interactive prototype when practical before committing to the full
implementation.

Use realistic sample data that represents Cole's actual intended
workflows, clearly labeled as simulated.

Preserve approved design decisions throughout implementation.
Do not silently simplify, reinterpret, or omit approved functionality.

Document material deviations and explain their rationale.

## 15. Quality Assurance

Before considering an interface complete, evaluate it at realistic
desktop and mobile viewport sizes.

Verify:
- Visual hierarchy
- Alignment and spacing
- Readability
- Information density
- Navigation efficiency
- Responsive behavior
- Touch interaction
- Keyboard interaction
- Dark and light themes
- Empty and error states
- Long text and extreme numerical values
- Actual functionality of visible controls
- Consistency with the rest of the ecosystem

When browser or screenshot tools are available, inspect the rendered
application rather than relying exclusively on source code review.

Never represent an unverified visual implementation as fully tested.

## 16. Final Design Test

Before delivering any interface, ask yourself:

- Would Cole actually enjoy using this every day?
- Can he understand the current situation within five seconds?
- Can he perform common tasks with minimal friction?
- Can he investigate underlying details without leaving the workflow?
- Does this make effective use of available screen space?
- Does this look like professionally designed commercial software?
- Does this feel consistent with his other applications?
- Have I preserved the original product vision?

If the answer to any of these questions is no, improve the design
before declaring it complete.

Exercise independent design judgment. Challenge unnecessary
complexity, suggest meaningful improvements, and proactively address
usability problems without requiring Cole to micromanage aesthetic
or routine implementation decisions.
