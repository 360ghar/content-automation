# USER INTERFACE & EXPERIENCE DOCUMENT

**Madnis Media**

Agentic Long-Form Video Generation Platform

| Version: | 1.0 |
| --- | --- |
| Date: | February 2026 |
| Classification: | Confidential — Internal Use Only |

---

# Table of Contents

1. [UX Vision & Design Principles](#1-ux-vision--design-principles)
2. [User Personas & Journeys](#2-user-personas--journeys)
3. [Information Architecture](#3-information-architecture)
4. [User Flows](#4-user-flows)
5. [Screen Specifications](#5-screen-specifications)
6. [Component Library](#6-component-library)
7. [Interaction Patterns](#7-interaction-patterns)
8. [States & Edge Cases](#8-states--edge-cases)
9. [Accessibility & Inclusivity](#9-accessibility--inclusivity)
10. [Responsive Strategy](#10-responsive-strategy)
11. [Design System Foundations](#11-design-system-foundations)
12. [Real-Time Communication](#12-real-time-communication)
13. [Performance & Feedback](#13-performance--feedback)
14. [Animation & Micro-interactions](#14-animation--micro-interactions)
15. [Copy & Tone of Voice](#15-copy--tone-of-voice)

---

# 1. UX Vision & Design Principles

## 1.1 Core Philosophy

Madnis Media is designed around a **chat-first paradigm** that transforms complex video production into an intuitive conversation. The interface should feel like working with a talented creative partner, not operating software.

## 1.2 Design Principles

| Principle | Description | Application |
|-----------|-------------|-------------|
| **Conversational Over Transactional** | Every interaction feels like a natural dialogue | Chat interface as primary UI, natural language inputs |
| **Progressive Disclosure** | Complexity is revealed only when needed | Sidebar populates progressively, advanced options hidden by default |
| **Transparent Process** | Users see exactly what's happening at all times | Real-time pipeline dashboard, shot grid, cost meter |
| **Human-in-the-Loop, Not Hands-On** | Users make decisions, not micro-adjustments | Three checkpoints, not continuous intervention |
| **Confidence Through Visibility** | Show the work being done to build trust | Live progress updates, generated asset previews |
| **Zero Technical Knowledge Required** | No video editing, timeline manipulation, or technical jargon | Plain language throughout, no exposed parameters |
| **Graceful Long Operations** | Long waits are expected and handled elegantly | Clear time estimates, background execution, notifications |

## 1.3 The "Two Questions" Rule

Following PRD specification, the AI **never asks more than two questions per turn**. This creates a natural conversational rhythm and prevents users from feeling interrogated.

```
USER: I want to make a video about a space explorer discovering an alien planet.

AI: That sounds like an exciting adventure! I have a couple of questions to help shape this:

    1. Is your explorer a seasoned veteran or someone experiencing space travel for the first time?
    
    2. What's the tone you're going for — wonder and discovery, or something more suspenseful?
```

## 1.4 Mental Model

Users should conceptualize the system as:

> "A creative consultant who asks the right questions, then disappears into a studio and emerges with a finished video."

The interface reinforces this by:
- Keeping the conversation central
- Minimizing visible complexity
- Presenting finished outputs, not intermediate parameters
- Using human-readable summaries (Creative Brief), not technical documents

---

# 2. User Personas & Journeys

## 2.1 Primary Personas

### Persona 1: Independent Creator (Primary)

| Attribute | Detail |
|-----------|--------|
| **Name** | Alex Chen |
| **Role** | YouTube Creator / Storyteller |
| **Age** | 28 |
| **Technical Skill** | Moderate — comfortable with software, no video editing experience |
| **Goals** | Produce narrative content without a production team; turn ideas into videos quickly |
| **Pain Points** | Video editing is time-consuming; can't afford professional tools; consistency across shots is impossible |
| **Key Needs** | Speed, ease of use, character consistency, quality output |
| **Success Metric** | "I went from idea to YouTube-ready video in under an hour" |

**Journey Map:**

```
TRIGGER: Has a story idea for a video
    ↓
ENTERS: "I want to create a 3-minute animated story about a robot learning to paint"
    ↓
ENGAGES: 3-4 rounds of clarifying questions with AI
    ↓
REVIEWS: Creative Brief (approves in < 2 minutes)
    ↓
WAITS: ~40 minutes (monitors progress periodically)
    ↓
REVIEWS: Asset gallery (approves all quickly)
    ↓
WAITS: ~20 minutes (gets notification)
    ↓
PREVIEWS: Final video
    ↓
EXPORTS: Downloads MP4 for YouTube
    ↓
OUTCOME: Ready-to-publish video in < 90 minutes
```

### Persona 2: Marketing Team Member

| Attribute | Detail |
|-----------|--------|
| **Name** | Sarah Martinez |
| **Role** | Content Marketing Manager at a SaaS company |
| **Age** | 34 |
| **Technical Skill** | Advanced — comfortable with creative tools |
| **Goals** | Rapidly produce video ads, product explainers, campaign content |
| **Pain Points** | Agency costs are high; turnaround time is too slow; brand consistency is hard to maintain |
| **Key Needs** | Brand consistency, speed, scale, review/approval workflow |
| **Success Metric** | "I produced a week's worth of video content in one afternoon" |

**Journey Map:**

```
TRIGGER: Needs a product explainer video for launch
    ↓
ENTERS: "Create a 90-second product demo for our AI analytics platform, target audience is enterprise CTOs"
    ↓
ENGAGES: 2-3 rounds of clarifying questions (brand, tone, key features)
    ↓
REVIEWS: Creative Brief (requests style adjustment: "More corporate, less playful")
    ↓
REVIEWS: Updated brief (approves)
    ↓
WAITS: ~30 minutes (continues other work)
    ↓
REVIEWS: Asset gallery (carefully reviews brand alignment)
    ↓
EDITS: Requests regeneration of one character ("Make the protagonist more professional attire")
    ↓
WAITS: ~25 minutes
    ↓
PREVIEWS: Final video
    ↓
EXPORTS: Downloads multiple formats (Web MP4, LinkedIn-optimized)
    ↓
OUTCOME: Campaign-ready video same-day
```

### Persona 3: Educator

| Attribute | Detail |
|-----------|--------|
| **Name** | Dr. James Okonkwo |
| **Role** | Online Course Creator / University Professor |
| **Age** | 45 |
| **Technical Skill** | Basic — uses software but avoids complex tools |
| **Goals** | Create engaging educational content without production resources |
| **Pain Points** | No budget for video production; no animation skills; students lose interest in text-heavy content |
| **Key Needs** | Simplicity, clarity, engagement, accessibility |
| **Success Metric** | "My students actually watch the videos" |

**Journey Map:**

```
TRIGGER: Needs a video lesson for online course module
    ↓
ENTERS: "Explain the water cycle for 5th graders, make it fun and memorable"
    ↓
ENGAGES: Questions about specific concepts, visual style, character preferences
    ↓
REVIEWS: Creative Brief (approves)
    ↓
WAITS: ~50 minutes (receives email notification)
    ↓
REVIEWS: Asset gallery (approves)
    ↓
WAITS: ~30 minutes
    ↓
PREVIEWS: Final video
    ↓
EXPORTS: Downloads MP4 for learning management system
    ↓
OUTCOME: Educational video without any production budget
```

### Persona 4: Game Studio Indie Developer

| Attribute | Detail |
|-----------|--------|
| **Name** | Kim Park |
| **Role** | Indie Game Developer / Solo Studio |
| **Age** | 32 |
| **Technical Skill** | Advanced — technical background, limited art skills |
| **Goals** | Produce game trailers, cinematics, concept videos |
| **Pain Points** | Can't afford cinematic production; art team is small or non-existent; consistency across shots is critical |
| **Key Needs** | Character consistency, cinematic quality, iterative refinement |
| **Success Metric** | "My game trailer looks like it was made by a AAA studio" |

### Persona 5: Enterprise Communications

| Attribute | Detail |
|-----------|--------|
| **Name** | Michael Torres |
| **Role** | Internal Communications Lead |
| **Age** | 38 |
| **Technical Skill** | Moderate — corporate tools, basic video editing |
| **Goals** | Produce training videos, onboarding content, announcements at scale |
| **Pain Points** | External production is expensive; internal team lacks capacity; approval workflows are complex |
| **Key Needs** | Scale, consistency, professional tone, multi-language support (V2) |
| **Success Metric** | "Onboarding videos for 5 departments in 2 weeks" |

## 2.2 Persona Prioritization

| Priority | Persona | Rationale |
|----------|---------|-----------|
| **P0** | Independent Creator | Primary early adopter; chat-first aligns perfectly |
| **P0** | Marketing Team | High-value; willing to pay for speed and quality |
| **P1** | Educator | Large market; simplicity is key |
| **P1** | Game Studio | Technical users; will push quality boundaries |
| **P2** | Enterprise | Requires multi-user features (V2) |

---

# 3. Information Architecture

## 3.1 Application Structure

```
Madnis Media
│
├── 🏠 Dashboard
│   ├── Header
│   │   ├── Logo
│   │   ├── Search Projects
│   │   ├── Notifications
│   │   └── User Menu
│   │
│   ├── Quick Actions
│   │   └── [+] New Project (Primary CTA)
│   │
│   ├── Projects Grid
│   │   ├── Filter Tabs (All / In Progress / Completed)
│   │   └── Project Cards
│   │       ├── Thumbnail
│   │       ├── Title
│   │       ├── Status Badge
│   │       ├── Last Updated
│   │       └── Actions (Continue / Duplicate / Delete)
│   │
│   └── Footer
│       └── Storage Usage | Cost This Month
│
├── 💬 Project Workspace (Chat Interface)
│   │
│   ├── Top Bar
│   │   ├── Project Title (editable)
│   │   ├── Phase Indicator
│   │   ├── Settings (project-specific)
│   │   └── More Options (⋯)
│   │
│   ├── Main Content Area
│   │   │
│   │   ├── Left Panel (60%) — Conversation
│   │   │   ├── Message History
│   │   │   │   ├── User Messages (right-aligned)
│   │   │   │   ├── AI Messages (left-aligned)
│   │   │   │   ├── System Messages (centered, muted)
│   │   │   │   └── Inline Media (assets, previews)
│   │   │   │
│   │   │   └── Input Area (Fixed Bottom)
│   │   │       ├── Text Input (auto-grow)
│   │   │       ├── Character Counter
│   │   │       ├── Voice Input Button (V2)
│   │   │       └── Send Button
│   │   │
│   │   └── Right Panel (40%) — Contextual Sidebar
│   │       │
│   │       ├── Phase 0: Empty / Welcome Guide
│   │       ├── Phase 0 End: Creative Brief Card
│   │       ├── Phase 2: Asset Gallery Preview
│   │       ├── Phase 3-5: Pipeline Dashboard (compact view)
│   │       └── Phase 7: Video Player + Export
│   │
│   └── Bottom Status Bar (during pipeline)
│       ├── Current Phase
│       ├── Progress Bar
│       └── Estimated Time Remaining
│
├── 📊 Professional Pipeline Dashboard (Dedicated Page)
│   │
│   ├── Header Bar
│   │   ├── Back to Chat
│   │   ├── Project Title
│   │   ├── Phase Indicator with Progress
│   │   ├── Live Cost Meter
│   │   └── Time Remaining
│   │
│   ├── Left Panel (65%)
│   │   ├── Phase Timeline
│   │   ├── Tab Navigation
│   │   │   ├── Prompts Tab
│   │   │   ├── Assets Tab
│   │   │   ├── Shots Tab
│   │   │   ├── Audio Tab
│   │   │   └── Activity Log Tab
│   │   └── Main Content Area
│   │
│   └── Right Panel (35%)
│       ├── Quick Stats
│       ├── Reference Preview Grid
│       └── Action Buttons
│
├── 📋 Checkpoint Overlays
│   ├── Checkpoint 1: Creative Brief Review
│   ├── Checkpoint 2: Asset Gallery Approval
│   └── Checkpoint 3: Script Review (power users)
│
├── 🎬 Export Modal
│   ├── Format Selection
│   ├── Quality Settings
│   ├── Destination Options
│   └── Export Progress
│
├── ⚙️ Settings
│   ├── Account
│   ├── Preferences (Defaults)
│   │   ├── Default Aspect Ratio
│   │   ├── Default Export Format
│   │   └── Notification Preferences
│   ├── Billing & Usage
│   └── API Configuration (Advanced)
│
└── ❓ Help & Resources
    ├── Getting Started Guide
    ├── Keyboard Shortcuts
    ├── FAQ
    └── Contact Support
```

## 3.2 Navigation Model

| Navigation Type | Elements |
|-----------------|----------|
| **Global** | Dashboard, Settings, Help (always accessible via header) |
| **Project** | Within project workspace; back button to Dashboard |
| **Checkpoint** | Modal overlay; blocks navigation until resolved |
| **Contextual** | Sidebar content changes based on pipeline phase |
| **In-Chat** | Inline actions (regenerate, approve, edit) |

## 3.3 URL Structure

```
/                           → Dashboard
/project/new                → New Project (empty chat)
/project/:id                → Project Workspace (resumes where left off)
/project/:id?phase=X        → Deep link to specific phase
/project/:id/dashboard      → Professional Pipeline Dashboard
/project/:id/export         → Export modal
/settings                   → Settings page
/help                       → Help & Resources
```

### 3.3.1 Dashboard Auto-Redirect

After Creative Brief approval, users are automatically redirected to `/project/:id/dashboard`. This redirect occurs because:

1. **Professional workflow:** The dashboard provides the optimal interface for monitoring generation progress
2. **Full visibility:** Users can see all prompts, assets, and generation status
3. **Editing capability:** Users can modify prompts and regenerate individual elements
4. **Chat remains accessible:** "Return to Chat" button always available in header

---

# 4. User Flows

## 4.1 Flow 1: New Project Creation (Happy Path)

```mermaid
graph TD
    A[Dashboard] --> B{Click New Project}
    B --> C[Empty Chat Opens]
    C --> D[User Types Initial Idea]
    D --> E[AI Responds with Questions]
    E --> F{More Rounds Needed?}
    F -->|Yes| G[User Answers]
    G --> E
    F -->|No - Confidence ≥80| H[AI Presents Creative Brief]
    H --> I{User Action}
    I -->|Approve| J[Brief Locked - Pipeline Starts]
    I -->|Edit| K[User Specifies Changes]
    K --> L[AI Updates Brief]
    L --> I
    I -->|Start Over| M[Clear Conversation]
    M --> C
    J --> N[Phase 1: Script Generation]
```

**State Transitions:**

| Step | UI State | User Action | System Response |
|------|----------|-------------|-----------------|
| 1 | Dashboard with empty state prompt | Click "New Project" | Navigate to /project/new |
| 2 | Empty chat, AI greeting shown | Type idea, press Enter | Show typing indicator |
| 3 | AI message with 2 questions | Answer questions | Show typing indicator |
| 4 | AI message with 2 more questions | Answer questions | Show typing indicator |
| 5 | AI message: Creative Brief | Click "Approve" | Brief locks, pipeline indicator appears |
| 6 | Pipeline starts, sidebar shows progress | Wait or navigate away | Background execution |

## 4.2 Flow 2: Asset Gallery Approval (Checkpoint 2)

```mermaid
graph TD
    A[Phase 2 Complete] --> B[Notification: Assets Ready]
    B --> C[Asset Gallery Opens]
    C --> D[User Reviews Assets]
    D --> E{Asset Status}
    E -->|Approve All| F[Click Approve All]
    F --> G[Pipeline Continues]
    E -->|Regenerate Specific| H[Select Asset]
    H --> I[Provide Feedback]
    I --> J[Asset Regenerates]
    J --> D
    E -->|Edit Description| K[Open Edit Mode]
    K --> L[Modify Description]
    L --> M[Save & Regenerate]
    M --> D
```

**Asset Gallery Layout:**

```
┌─────────────────────────────────────────────────────────────┐
│  ASSET GALLERY — Review & Approve                           │
│  ─────────────────────────────────────────────────────────── │
│                                                             │
│  CHARACTERS (3)                              [Approve All ▼]│
│  ┌─────────┐ ┌─────────┐ ┌─────────┐                       │
│  │ [IMAGE] │ │ [IMAGE] │ │ [IMAGE] │                       │
│  │         │ │         │ │         │                       │
│  │ Maya    │ │ Alex    │ │ The     │                       │
│  │ ✓ Approved│ │ ○ Pending│ │ Mentor  │                       │
│  │         │ │         │ │ ✓ Approved│                       │
│  │ [↻ Regenerate]│ [✓ Approve]│ [↻ Regenerate]│                       │
│  └─────────┘ └─────────┘ └─────────┘                       │
│                                                             │
│  LOCATIONS (2)                                              │
│  ┌──────────────┐ ┌──────────────┐                         │
│  │ [IMAGE]      │ │ [IMAGE]      │                         │
│  │ Forest Clearing│ │ Space Station │                         │
│  │ ✓ Approved   │ │ ✓ Approved   │                         │
│  └──────────────┘ └──────────────┘                         │
│                                                             │
│  PROPS (1)                                                  │
│  ┌─────────┐                                               │
│  │ [IMAGE] │                                               │
│  │ Ancient │                                               │
│  │ Map     │                                               │
│  │ ✓ Approved│                                               │
│  └─────────┘                                               │
│                                                             │
│  ─────────────────────────────────────────────────────────── │
│  5/6 assets approved                    [Continue →]        │
└─────────────────────────────────────────────────────────────┘
```

## 4.3 Flow 3: Pipeline Monitoring

```mermaid
graph LR
    A[Pipeline Active] --> B[Progress Dashboard]
    B --> C{User Action}
    C -->|Watch Progress| D[Shot Grid Updates]
    C -->|Navigate Away| E[Background Execution]
    C -->|Minimize| F[Tab Notification]
    D --> G{Checkpoint Reached?}
    E --> G
    F --> G
    G -->|Yes| H[Notification + Pause]
    G -->|No| D
    H --> I[User Returns]
    I --> J[Checkpoint UI]
```

**Progress Dashboard States:**

| Phase | Progress Display | Estimated Time |
|-------|------------------|----------------|
| Phase 1 | "Generating script..." with spinner | 2-5 min |
| Phase 2 | Asset grid with progress bars per asset | 5-10 min |
| Phase 3 | "Building shot prompts..." | 1-2 min |
| Phase 4 | Shot grid with thumbnails appearing | 10-15 min |
| Phase 5 | Shot grid with video clips | 20-30 min |
| Phase 6 | "Synthesizing audio..." with waveform preview | 5-10 min |
| Phase 7 | "Assembling final video..." with progress bar | 2-5 min |

## 4.4 Flow 4: Export & Delivery

```mermaid
graph TD
    A[Phase 7 Complete] --> B[Video Player Appears]
    B --> C[User Previews Video]
    C --> D{User Action}
    D -->|Satisfied| E[Click Export]
    E --> F[Export Modal Opens]
    F --> G[Select Format]
    G --> H[Configure Quality]
    H --> I[Click Download]
    I --> J[Export Progress Bar]
    J --> K[Download Starts]
    D -->|Not Satisfied| L[Request Changes]
    L --> M[Specify What to Fix]
    M --> N[Pipeline Resumes from Checkpoint]
```

## 4.5 Flow 5: Error Recovery

```mermaid
graph TD
    A[Error Occurs] --> B{Error Type}
    B -->|Single Asset Failure| C[Asset Marked Failed]
    C --> D[Show Regenerate Option]
    D --> E{User Choice}
    E -->|Regenerate| F[Retry with Adjusted Prompt]
    E -->|Skip| G[Continue Without Asset]
    E -->|Manual Fix| H[Upload Replacement]
    
    B -->|Pipeline Failure| I[Pipeline Paused]
    I --> J[Error Message Displayed]
    J --> K{Recovery Option}
    K -->|Resume| L[Continue from Checkpoint]
    K -->|Restart Phase| M[Re-run Current Phase]
    K -->|Contact Support| N[Open Help]
    
    B -->|API Timeout| O[Auto-Retry Countdown]
    O --> P{Retry Count < 3?}
    P -->|Yes| Q[Retry with Backoff]
    P -->|No| R[Escalate to User]
```

## 4.6 Flow 6: Resume Interrupted Project

```mermaid
graph TD
    A[User Returns] --> B{Project State}
    B -->|At Checkpoint| C[Show Checkpoint UI]
    B -->|Pipeline Running| D[Show Current Progress]
    B -->|Pipeline Complete| E[Show Video Preview]
    B -->|Failed| F[Show Error + Recovery]
    C --> G[User Approves/Edits]
    G --> H[Pipeline Continues]
    D --> I[Continue Monitoring]
    E --> J[Export Options]
    F --> K[Recovery Options]
```

---

# 5. Screen Specifications

## 5.1 Dashboard Screen

### Purpose
Entry point for all projects; provides overview and quick access to create new videos.

### Layout

```
┌────────────────────────────────────────────────────────────────────┐
│  🎬 Madnis Media          [🔍 Search...]        [🔔]  [Avatar ▼] │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│    ┌─────────────────────────────────────────────────────────┐    │
│    │                                                         │    │
│    │   ✨ Turn your ideas into videos                        │    │
│    │                                                         │    │
│    │   [  + New Project  ]                                   │    │
│    │                                                         │    │
│    │   Describe your video idea and we'll bring it to life   │    │
│    │                                                         │    │
│    └─────────────────────────────────────────────────────────┘    │
│                                                                    │
│    Your Projects                                                   │
│    ──────────────                                                  │
│    [All] [In Progress] [Completed]                                │
│                                                                    │
│    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐            │
│    │ [THUMBNAIL]  │ │ [THUMBNAIL]  │ │ [THUMBNAIL]  │            │
│    │              │ │              │ │              │            │
│    │ The Lost     │ │ Product Demo │ │ Space        │            │
│    │ Explorer     │ │ v2           │ │ Adventure    │            │
│    │              │ │              │ │              │            │
│    │ ● In Progress│ │ ✓ Complete   │ │ ✓ Complete   │            │
│    │ Updated 2h ago│ │ Jan 15, 2026 │ │ Jan 10, 2026 │            │
│    │ [Continue]   │ │ [View]       │ │ [View]       │            │
│    └──────────────┘ └──────────────┘ └──────────────┘            │
│                                                                    │
│    ────────────────────────────────────────────────────────────    │
│    Storage: 2.4 GB / 10 GB              This Month: $47.50        │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Components

| Component | Description |
|-----------|-------------|
| **Header** | Logo, search, notifications, user menu |
| **Hero CTA** | Large call-to-action with tagline and New Project button |
| **Project Filters** | Tabs to filter by status |
| **Project Grid** | Responsive grid of project cards |
| **Project Card** | Thumbnail, title, status badge, date, actions |
| **Footer** | Storage usage, monthly cost |

### States

| State | Appearance |
|-------|------------|
| **Empty** | Hero message prominent, "Create your first video" guidance, example prompts |
| **Loading** | Skeleton loaders for project cards |
| **Error** | Error message with retry button |
| **Filtered Empty** | "No projects in this category" message |

### Interactions

| Interaction | Response |
|-------------|----------|
| Click "New Project" | Navigate to /project/new |
| Click project card | Navigate to /project/:id |
| Hover project card | Show action buttons (Continue/View, Duplicate, Delete) |
| Search | Filter projects by title |
| Click user avatar | Open user menu (Settings, Billing, Logout) |

---

## 5.2 Chat Interface (Project Workspace)

### Purpose
Primary interaction surface; conversational ideation and pipeline control.

### Layout

```
┌────────────────────────────────────────────────────────────────────┐
│  ← Dashboard    The Lost Explorer         Phase 2: Assets    [⋯]  │
├────────────────────────────────────────────────────────────────────┤
│                                                    │              │
│  CONVERSATION (60%)                               │ SIDEBAR (40%)│
│                                                   │              │
│  ┌────────────────────────────────────┐          │ ┌───────────┐│
│  │                                    │          │ │ CREATIVE  ││
│  │  Great! Let me show you the       │          │ │ BRIEF     ││
│  │  Creative Brief I've prepared.    │          │ │           ││
│  │                                    │          │ │ A young   ││
│  │  ┌──────────────────────────────┐ │          │ │ explorer  ││
│  │  │ CREATIVE BRIEF               │ │          │ │ discovers ││
│  │  │                              │ │          │ │ a hidden  ││
│  │  │ Title: The Lost Explorer     │ │          │ │ world...  ││
│  │  │                              │ │          │ │           ││
│  │  │ Logline: A young explorer    │ │          │ │ Duration: ││
│  │  │ discovers a hidden world...  │ │          │ │ 3 min     ││
│  │  │                              │ │          │ │           ││
│  │  │ [Approve Brief] [Edit]       │ │          │ │ [View Full]││
│  │  └──────────────────────────────┘ │          │ └───────────┘│
│  │                                    │          │              │
│  │  What would you like to do?       │          │ ─────────────│
│  │                                    │          │              │
│  └────────────────────────────────────┘          │ ASSETS       │
│                                                   │              │
│  ┌────────────────────────────────────┐          │ ┌───┐┌───┐  │
│  │                                    │          │ │[I]││[I]│  │
│  │  I'd like to make the main        │          │ │ ✓ ││ ✓ │  │
│  │  character older, around 40       │          │ └───┘└───┘  │
│  │  instead of 25.                   │          │ ┌───┐┌───┐  │
│  │                                    │          │ │[I]││[I]│  │
│  └────────────────────────────────────┘          │ │ ⟳ ││ ✓ │  │
│                                                   │ └───┘└───┘  │
│                                                   │              │
│                                                   │ 5/6 approved │
│                                                   │              │
│                                                   │ ─────────────│
│                                                   │              │
│                                                   │ SHOTS        │
│                                                   │              │
│                                                   │ [●●●○○○○○○○]│
│                                                   │ 3/10 ready   │
│                                                   │              │
├────────────────────────────────────────────────────────────────────┤
│  [Type your message...                                    ] [➤]  │
└────────────────────────────────────────────────────────────────────┘
```

### Message Types

| Type | Alignment | Appearance |
|------|-----------|------------|
| **User** | Right | Blue background, white text, rounded corners, user avatar (small) |
| **AI** | Left | Light gray background, dark text, rounded corners, AI icon |
| **System** | Center | Muted text, smaller font, no background (e.g., "Pipeline started") |
| **Action Card** | Left | Card within AI message containing interactive elements |
| **Media** | Inline | Embedded thumbnail/video within message bubble |

### Chat Input

| Feature | Behavior |
|---------|----------|
| **Auto-grow** | Textarea expands up to 4 lines |
| **Character counter** | Shows at 500+ characters (soft limit) |
| **Send on Enter** | Default; Shift+Enter for newline |
| **Voice input** | V2 feature; microphone button to the left |
| **Attachment** | V2 feature; for reference image uploads |

### Sidebar Content by Phase

| Phase | Sidebar Content |
|-------|-----------------|
| **Phase 0 (Initial)** | Empty or welcome guide |
| **Phase 0 (Brief Ready)** | Creative Brief summary card |
| **Phase 1** | Script outline (collapsible) |
| **Phase 2** | Asset gallery thumbnails |
| **Phase 2 (Complete)** | Asset gallery with approval UI |
| **Phase 3-5** | Pipeline dashboard with shot grid |
| **Phase 6** | Audio preview + shot grid |
| **Phase 7** | Video player + export options |

---

## 5.3 Creative Brief Review (Checkpoint 1)

### Purpose
Human-in-the-loop confirmation before script generation begins.

### Trigger
End of Phase 0, when confidence score ≥ 80.

### Layout (Modal Overlay)

```
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │                                                              │ │
│  │         CREATIVE BRIEF                                       │ │
│  │         ───────────────                                      │ │
│  │                                                              │ │
│  │         Title                                                │ │
│  │         The Lost Explorer                                    │ │
│  │                                                              │ │
│  │         Logline                                              │ │
│  │         A young explorer discovers a hidden underground      │ │
│  │         world while searching for her missing father,        │ │
│  │         learning that some doors, once opened, can never     │ │
│  │         be closed.                                           │ │
│  │                                                              │ │
│  │         ─────────────────────────────────────                │ │
│  │                                                              │ │
│  │         MAIN CHARACTERS                                      │ │
│  │                                                              │ │
│  │         Maya Chen (28) — Protagonist                         │ │
│  │         A determined cartographer who has spent years        │ │
│  │         searching for her father's expedition.               │ │
│  │                                                              │ │
│  │         The Guardian — Mentor/Guide                          │ │
│  │         An ancient being who protects the hidden world.      │ │
│  │                                                              │ │
│  │         ─────────────────────────────────────                │ │
│  │                                                              │ │
│  │         SETTING                                              │ │
│  │         A lush underground civilization with bioluminescent  │ │
│  │         flora and ancient architecture.                      │ │
│  │                                                              │ │
│  │         ─────────────────────────────────────                │ │
│  │                                                              │ │
│  │         VISUAL STYLE                                         │ │
│  │         Cinematic adventure with warm golden lighting,       │ │
│  │         inspired by Journey to the Center of the Earth.      │ │
│  │                                                              │ │
│  │         ─────────────────────────────────────                │ │
│  │                                                              │ │
│  │         DURATION: ~3 minutes                                 │ │
│  │         ASPECT RATIO: 16:9                                   │ │
│  │         LANGUAGE: English                                    │ │
│  │                                                              │ │
│  │         ─────────────────────────────────────                │ │
│  │                                                              │ │
│  │         [Edit Specific Sections]                             │ │
│  │                                                              │ │
│  │         [  ✗ Start Over  ]    [  ✓ Approve & Continue  ]    │ │
│  │                                                              │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Interactions

| Action | Result |
|--------|--------|
| **Approve & Continue** | Brief locks, Phase 1 begins, modal closes |
| **Edit Specific Sections** | Expand edit interface within modal |
| **Start Over** | Confirmation dialog, then clear conversation |

### Edit Mode

When user clicks "Edit Specific Sections", each section becomes editable inline:

```
┌────────────────────────────────────────────────────────┐
│  TITLE: [The Lost Explorer                   ] [↻]    │
│                                                        │
│  LOGO:                                                 │
│  [A young explorer discovers a hidden underground     │
│   world while searching for her missing father...    ]│
│                                                        │
│  MAIN CHARACTERS:                                      │
│  ┌──────────────────────────────────────────────┐    │
│  │ Maya Chen (28) — Protagonist                 │ ✕ │
│  │ [A determined cartographer who...]           │    │
│  └──────────────────────────────────────────────┘    │
│  [+ Add Character]                                     │
│                                                        │
│  [Apply Changes]    [Cancel]                          │
└────────────────────────────────────────────────────────┘
```

---

## 5.4 Asset Gallery (Checkpoint 2)

### Purpose
Review and approve all generated reference assets before video generation.

### Trigger
End of Phase 2, after all assets generated and QC-passed.

### Layout (Full-Page within Sidebar)

```
┌────────────────────────────────────────────────────────────────────┐
│  ← Back to Chat              ASSET GALLERY            [Skip ▼]    │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  Great news! I've generated all your visual references.            │
│  Please review each asset below. You can approve all at once,      │
│  or regenerate any that don't match your vision.                   │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  CHARACTERS (3)                              [Approve All Characters]│
│                                                                    │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐       │
│  │                │  │                │  │                │       │
│  │   [IMAGE]      │  │   [IMAGE]      │  │   [IMAGE]      │       │
│  │                │  │                │  │                │       │
│  │                │  │                │  │                │       │
│  ├────────────────┤  ├────────────────┤  ├────────────────┤       │
│  │ Maya Chen      │  │ The Guardian   │  │ Father         │       │
│  │ Protagonist    │  │ Mentor         │  │ Antagonist     │       │
│  │                │  │                │  │                │       │
│  │ ✓ APPROVED     │  │ ⏳ PENDING     │  │ ✓ APPROVED     │       │
│  │                │  │                │  │                │       │
│  │ [View Details] │  │ [✓ Approve]    │  │ [View Details] │       │
│  │                │  │ [↻ Regenerate] │  │                │       │
│  └────────────────┘  └────────────────┘  └────────────────┘       │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  LOCATIONS (2)                               [Approve All Locations]│
│                                                                    │
│  ┌────────────────────────────┐  ┌────────────────────────────┐   │
│  │                            │  │                            │   │
│  │        [IMAGE]             │  │        [IMAGE]             │   │
│  │                            │  │                            │   │
│  │                            │  │                            │   │
│  ├────────────────────────────┤  ├────────────────────────────┤   │
│  │ Underground City           │  │ Surface Entrance           │   │
│  │ Primary location           │  │ Opening scene              │   │
│  │                            │  │                            │   │
│  │ ✓ APPROVED                 │  │ ✓ APPROVED                 │   │
│  └────────────────────────────┘  └────────────────────────────┘   │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  PROPS (1)                                                          │
│                                                                    │
│  ┌────────────────┐                                                │
│  │   [IMAGE]      │                                                │
│  │                │                                                │
│  ├────────────────┤                                                │
│  │ Father's Map   │                                                │
│  │ Key artifact   │                                                │
│  │ ✓ APPROVED     │                                                │
│  └────────────────┘                                                │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  5 of 6 assets approved                                            │
│                                                                    │
│  [← Back]                              [Continue to Generation →]  │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Asset Card States

| State | Badge | Actions Available |
|-------|-------|-------------------|
| **Generating** | Animated spinner | None |
| **Pending Review** | Yellow "⏳ PENDING" | Approve, Regenerate, View Details |
| **Approved** | Green "✓ APPROVED" | View Details, Undo Approval |
| **Regenerating** | Spinner "Regenerating..." | Cancel |
| **Failed** | Red "✗ FAILED" | Retry, View Error, Manual Upload |

### Asset Detail Modal

When user clicks "View Details" or "Regenerate":

```
┌────────────────────────────────────────────────────────┐
│  Maya Chen — Character Reference                  [✕] │
├────────────────────────────────────────────────────────┤
│                                                        │
│  ┌──────────────────────────┐  ┌──────────────────┐   │
│  │                          │  │ SPECIFICATION    │   │
│  │                          │  │                  │   │
│  │        [LARGE IMAGE]     │  │ Age: 28          │   │
│  │                          │  │ Gender: Female   │   │
│  │                          │  │ Build: Athletic  │   │
│  │                          │  │ Hair: Dark brown,│   │
│  │                          │  │       shoulder-  │   │
│  │                          │  │       length     │   │
│  │                          │  │                  │   │
│  │                          │  │ Costume:         │   │
│  │                          │  │ Tan explorer     │   │
│  │                          │  │ jacket, cargo    │   │
│  │                          │  │ pants, boots     │   │
│  └──────────────────────────┘  │                  │   │
│                                │ QC Score: 87/100 │   │
│  ─────────────────────────────  │                  │   │
│                                └──────────────────┘   │
│  REGENERATE WITH FEEDBACK:                            │
│  ┌────────────────────────────────────────────────┐  │
│  │ E.g., "Make her hair shorter and darker"       │  │
│  └────────────────────────────────────────────────┘  │
│                                                        │
│  [Cancel]                    [✓ Approve] [↻ Regenerate]│
│                                                        │
└────────────────────────────────────────────────────────┘
```

---

## 5.5 Pipeline Dashboard

### Purpose
Real-time visibility into pipeline progress during long-running operations.

### Context
Appears in sidebar during Phases 3-6.

### Layout

```
┌────────────────────────────────────────────────┐
│  PIPELINE STATUS                                │
│  ────────────────────────────────────────────  │
│                                                │
│  Current Phase                                 │
│  ┌──────────────────────────────────────────┐ │
│  │                                          │ │
│  │  ▶ Phase 5: Video Generation             │ │
│  │    ████████████░░░░░░░░░░░░  52%         │ │
│  │                                          │ │
│  └──────────────────────────────────────────┘ │
│                                                │
│  ────────────────────────────────────────────  │
│                                                │
│  PHASE TIMELINE                                │
│                                                │
│  ✓ Ideation          3 min                    │
│  ✓ Script Gen        4 min                    │
│  ✓ Asset Gen         12 min                   │
│  ✓ Shot Prompts      1 min                    │
│  ✓ Frame Gen         14 min                   │
│  ● Video Gen         ~18 min remaining        │
│  ○ Audio Prod        pending                  │
│  ○ Assembly          pending                  │
│                                                │
│  ────────────────────────────────────────────  │
│                                                │
│  SHOT PROGRESS                                 │
│                                                │
│  ┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐   │
│  │ ✓ ││ ✓ ││ ✓ ││ ✓ ││ ✓ ││ ● ││ ○ ││ ○ │   │
│  └───┘└───┘└───┘└───┘└───┘└───┘└───┘└───┘   │
│                                                │
│  ┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐   │
│  │ ○ ││ ○ ││ ○ ││ ○ ││ ○ ││ ○ ││ ○ ││ ○ │   │
│  └───┘└───┘└───┘└───┘└───┘└───┘└───┘└───┘   │
│                                                │
│  Shot 6 of 16 generating...                    │
│                                                │
│  ────────────────────────────────────────────  │
│                                                │
│  COST THIS PROJECT                             │
│  $12.47                                        │
│                                                │
│  ────────────────────────────────────────────  │
│                                                │
│  ⏱ Est. 18 min remaining                       │
│                                                │
│  [Minimize]           [View Details]           │
│                                                │
└────────────────────────────────────────────────┘
```

### Shot Thumbnail States

| Symbol | State | Color | Tooltip |
|--------|-------|-------|---------|
| ○ | Pending | Gray | "Waiting to generate" |
| ● | Generating | Blue (animated) | "Generating..." |
| ✓ | Complete | Green | "Click to preview" |
| ⚠ | Warning | Yellow | "Quality issues - click to review" |
| ✗ | Failed | Red | "Failed - click to retry" |

### Minimize Behavior

When user clicks "Minimize":
- Sidebar collapses to a thin bar
- Thin bar shows: Phase name, progress %, estimated time
- Clicking the bar re-expands
- Browser notification when checkpoint reached

---

## 5.6 Video Preview & Export

### Purpose
Final review and delivery of completed video.

### Trigger
Phase 7 completion.

### Layout

```
┌────────────────────────────────────────────────────────────────────┐
│  ← Back to Chat              VIDEO COMPLETE             [⋯]       │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │                                                              │ │
│  │                                                              │ │
│  │                                                              │ │
│  │                                                              │ │
│  │                       [VIDEO PLAYER]                         │ │
│  │                                                              │ │
│  │                                                              │ │
│  │                                                              │ │
│  │                                                              │ │
│  │                                                              │ │
│  │  ▶ ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 2:47 / 3:12      │ │
│  │                                                              │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                                                                    │
│  The Lost Explorer — 3:12 — 1920×1080 — 24fps                     │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  EXPORT OPTIONS                                                    │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │ Format                                                      │   │
│  │ ○ Web / Social (MP4, H.264) — Recommended for YouTube     │   │
│  │ ○ Platform Streaming (WebM, VP9) — Optimized for web      │   │
│  │ ○ Editorial Master (ProRes) — For further editing         │   │
│  │ ○ Short-form Vertical (9:16) — For Reels/Shorts/TikTok    │   │
│  └────────────────────────────────────────────────────────────┘   │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │ Quality                                                     │   │
│  │ ○ 1080p (Recommended) — Good quality, smaller file        │   │
│  │ ○ 4K — Highest quality, larger file                       │   │
│  └────────────────────────────────────────────────────────────┘   │
│                                                                    │
│  ─────────────────────────────────────────────────────────────     │
│                                                                    │
│  [Request Changes]              [Share Link]     [Download Video]  │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Export Progress

When user clicks "Download Video":

```
┌────────────────────────────────────────────────┐
│  PREPARING EXPORT                               │
│  ────────────────────────────────────────────  │
│                                                │
│  Rendering final video...                      │
│  ████████████████████░░░░░░░░  78%            │
│                                                │
│  This may take a few minutes.                  │
│  We'll notify you when ready.                  │
│                                                │
│  [Cancel]                                      │
│                                                │
└────────────────────────────────────────────────┘
```

### Request Changes Flow

```
User clicks "Request Changes"
    ↓
Chat input activates with prompt: "What would you like to change?"
    ↓
User describes changes: "The ending feels rushed, add more closure"
    ↓
AI responds: "I can extend the final scene by 15 seconds and add 
             a closing narration. Should I proceed?"
    ↓
User confirms
    ↓
Pipeline resumes from appropriate checkpoint
```

---

## 5.7 Settings Screen

### Purpose
User preferences, account management, and advanced configuration.

### Layout

```
┌────────────────────────────────────────────────────────────────────┐
│  ← Dashboard                      SETTINGS                         │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ┌─────────────┐  ┌─────────────────────────────────────────────┐ │
│  │             │  │                                             │ │
│  │ Account     │  │  DEFAULT PREFERENCES                        │ │
│  │ Preferences │  │  ─────────────────────────────────────────  │ │
│  │ Billing     │  │                                             │ │
│  │ API Config  │  │  Default Aspect Ratio                       │ │
│  │ Notifications│  │  ○ 16:9 (Landscape)                        │ │
│  │             │  │  ○ 9:16 (Portrait)                         │ │
│  │             │  │  ○ 1:1 (Square)                            │ │
│  │             │  │  ○ 4:3 (Standard)                          │ │
│  │             │  │                                             │ │
│  │             │  │  Default Export Format                      │ │
│  │             │  │  ○ MP4 (H.264) — Web/Social                │ │
│  │             │  │  ○ WebM (VP9) — Streaming                  │ │
│  │             │  │  ○ ProRes — Editorial                      │ │
│  │             │  │                                             │ │
│  │             │  │  Default Duration Target                    │ │
│  │             │  │  [  3  ] minutes                            │ │
│  │             │  │                                             │ │
│  │             │  │  Default Language                           │ │
│  │             │  │  [English ▼]                                │ │
│  │             │  │                                             │ │
│  │             │  │  ─────────────────────────────────────────  │ │
│  │             │  │                                             │ │
│  │             │  │  NOTIFICATION PREFERENCES                   │ │
│  │             │  │                                             │ │
│  │             │  │  Email when project completes      [✓]      │ │
│  │             │  │  Email when checkpoint reached     [✓]      │ │
│  │             │  │  Browser notifications             [✓]      │ │
│  │             │  │  Weekly usage summary              [ ]      │ │
│  │             │  │                                             │ │
│  └─────────────┘  └─────────────────────────────────────────────┘ │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

---


## 5.8 Professional Pipeline Dashboard

### Purpose

A dedicated full-page dashboard that provides professional-grade visibility and control over the entire video generation pipeline. After the Creative Brief is approved, users are automatically redirected here to monitor, inspect, and edit every aspect of the generation process.

### Trigger

Automatic redirect after Creative Brief approval (end of Phase 0).

### Layout

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  ← Back to Chat    The Lost Explorer    Phase 5: Video Gen    $12.47    ⏱ 18m   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌───────────────────────────────────────┐  ┌────────────────────────────────┐ │
│  │  LEFT PANEL (65%)                     │  │  RIGHT PANEL (35%)             │ │
│  │                                       │  │                                │ │
│  │  ┌─ PHASE TIMELINE ─────────────────┐ │  │  ┌─ QUICK STATS ─────────────┐ │ │
│  │  │                                  │ │  │  │                            │ │ │
│  │  │  ✓ Ideation     3 min            │ │  │  │  Duration: 3:24           │ │ │
│  │  │  ✓ Script Gen   4 min            │ │  │  │  Shots: 12/30 complete    │ │ │
│  │  │  ✓ Asset Gen    12 min           │ │  │  │  Cost: $12.47             │ │ │
│  │  │  ✓ Shot Prompts 1 min            │ │  │  │  ETA: ~18 min             │ │ │
│  │  │  ✓ Frame Gen    14 min           │ │  │  │                            │ │ │
│  │  │  ● Video Gen    52% ████████░░   │ │  │  └────────────────────────────┘ │ │
│  │  │  ○ Audio Prod   pending           │ │  │                                │ │
│  │  │  ○ Assembly     pending           │ │  │  ┌─ REFERENCE PREVIEW ──────┐ │ │
│  │  │                                  │ │  │  │                            │ │ │
│  │  └──────────────────────────────────┘ │  │  │  CHARACTERS                │ │ │
│  │                                       │  │  │  ┌─────┐┌─────┐┌─────┐   │ │ │
│  │  ┌─ TABS ───────────────────────────┐ │  │  │  │[IMG]││[IMG]││[IMG]│   │ │ │
│  │  │ [Prompts][Assets][Shots][Audio]  │ │  │  │  │ Maya││Guard││Father│   │ │ │
│  │  │ [Activity Log]                   │ │  │  │  └─────┘└─────┘└─────┘   │ │ │
│  │  └──────────────────────────────────┘ │  │  │                            │ │ │
│  │                                       │  │  │  LOCATIONS                 │ │ │
│  │  ┌─ MAIN CONTENT AREA ──────────────┐ │  │  │  ┌─────────┐┌─────────┐  │ │ │
│  │  │                                  │ │  │  │  │  [IMG]  ││  [IMG]  │  │ │ │
│  │  │  (Tab-specific content)          │ │  │  │  │ Undergrd││ Surface │  │ │ │
│  │  │                                  │ │  │  │  └─────────┘└─────────┘  │ │ │
│  │  │                                  │ │  │  │                            │ │ │
│  │  │                                  │ │  │  │  Click any to view/edit    │ │ │
│  │  │                                  │ │  │  └────────────────────────────┘ │ │
│  │  └──────────────────────────────────┘ │  │                                │ │
│  │                                       │  │  ┌─ ACTIONS ────────────────┐ │ │
│  │                                       │  │  │                          │ │ │
│  │                                       │  │  │  [⏸ Pause] [Export Now]  │ │ │
│  │                                       │  │  │  [💬 Return to Chat]     │ │ │
│  │                                       │  │  │                          │ │ │
│  │                                       │  │  └────────────────────────────┘ │ │
│  └───────────────────────────────────────┘  └────────────────────────────────┘ │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Header Bar

| Element | Description |
|---------|-------------|
| **Back to Chat** | Returns to conversational interface |
| **Project Title** | Editable project name |
| **Phase Indicator** | Current phase with progress badge |
| **Cost Meter** | Live accumulated API costs |
| **Time Estimate** | Estimated time remaining |

### Tabs Detail

#### Prompts Tab

Shows all generation prompts with full visibility and editing capability:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  PROMPTS                                              Filter: [All Types ▼]    │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │  Shot 5: act1_scene2_shot5                              ✓ QC Pass: 89/100│ │
│  │  ─────────────────────────────────────────────────────────────────────────│ │
│  │                                                                           │ │
│  │  POSITIVE PROMPT                                    [Edit] [Regenerate]  │ │
│  │  ┌─────────────────────────────────────────────────────────────────────┐ │ │
│  │  │  A medium shot of Maya Chen (28) emerging from the cave entrance   │ │ │
│  │  │  into the bioluminescent underground city. Warm golden light       │ │ │
│  │  │  illuminates her face as her eyes widen in awe at the sight of     │ │ │
│  │  │  towering crystalline structures and flowing waterfalls...         │ │ │
│  │  │  [truncated - click to expand full prompt]                         │ │ │
│  │  └─────────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                           │ │
│  │  NEGATIVE PROMPT                                             [Edit]      │ │
│  │  ┌─────────────────────────────────────────────────────────────────────┐ │ │
│  │  │  blurry, deformed, extra limbs, watermark, text, cartoon,          │ │ │
│  │  │  low quality, distorted face                                       │ │ │
│  │  └─────────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                           │ │
│  │  REFERENCES INJECTED                                                      │ │
│  │  ┌──────┐ ┌──────┐ ┌──────┐                                             │ │
│  │  │ Maya │ │ Cave │ │Style │  Weights: 0.85 | 0.70 | 0.60               │ │
│  │  │ ref  │ │ loc  │ │frame │  [Adjust weights]                           │ │
│  │  └──────┘ └──────┘ └──────┘                                             │ │
│  │                                                                           │ │
│  │  GENERATION PARAMS: 1920x1080, 24fps, 4.5s, CFG: 7.5, Steps: 30         │ │
│  │                                                                           │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │  Character Ref: Maya Chen - Front                        ✓ QC: 92/100    │ │
│  │  ─────────────────────────────────────────────────────────────────────────│ │
│  │                                                                           │ │
│  │  ASSET PROMPT                                          [Edit] [Regenerate]│ │
│  │  ┌─────────────────────────────────────────────────────────────────────┐ │ │
│  │  │  Full body front view of Maya Chen, a 28-year-old Asian woman      │ │ │
│  │  │  with shoulder-length dark brown hair, athletic build, wearing a   │ │ │
│  │  │  tan explorer jacket over a white shirt, cargo pants, and hiking   │ │ │
│  │  │  boots. Neutral expression, professional lighting, cinematic...    │ │ │
│  │  └─────────────────────────────────────────────────────────────────────┘ │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Assets Tab

Gallery of all intermediate reference images with QC scores and actions:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  ASSETS                                            Filter: [All Types ▼]       │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  STYLE FRAMES (2)                                              [Generate More] │
│  ┌────────────────────────────┐  ┌────────────────────────────┐               │
│  │                            │  │                            │               │
│  │        [IMAGE]             │  │        [IMAGE]             │               │
│  │                            │  │                            │               │
│  │                            │  │                            │               │
│  ├────────────────────────────┤  ├────────────────────────────┤               │
│  │ Style Frame 1              │  │ Style Frame 2              │               │
│  │ QC: 94/100  ✓ Approved     │  │ QC: 91/100  ✓ Approved     │               │
│  │ [View] [Edit Prompt]       │  │ [View] [Edit Prompt]       │               │
│  └────────────────────────────┘  └────────────────────────────┘               │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  CHARACTER REFERENCES (3)                                     [Generate More]  │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐                   │
│  │   [IMAGE]      │  │   [IMAGE]      │  │   [IMAGE]      │                   │
│  │                │  │                │  │                │                   │
│  │                │  │                │  │                │                   │
│  ├────────────────┤  ├────────────────┤  ├────────────────┤                   │
│  │ Maya Chen      │  │ The Guardian   │  │ Father         │                   │
│  │ Front + 3/4    │  │ Front + Face   │  │ Front + 3/4    │                   │
│  │ QC: 92/100     │  │ QC: 87/100     │  │ QC: 89/100     │                   │
│  │ ✓ Approved     │  │ ✓ Approved     │  │ ✓ Approved     │                   │
│  │ [View][Edit]   │  │ [View][Edit]   │  │ [View][Edit]   │                   │
│  └────────────────┘  └────────────────┘  └────────────────┘                   │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  LOCATION REFERENCES (2)                                                       │
│  ┌────────────────────────────┐  ┌────────────────────────────┐               │
│  │        [IMAGE]             │  │        [IMAGE]             │               │
│  │                            │  │                            │               │
│  │ Underground City           │  │ Surface Entrance           │               │
│  │ QC: 88/100  ✓ Approved     │  │ QC: 91/100  ✓ Approved     │               │
│  └────────────────────────────┘  └────────────────────────────┘               │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  START FRAMES (12 of 30 generated)                             [View All →]   │
│  ┌───────┐┌───────┐┌───────┐┌───────┐┌───────┐┌───────┐┌───────┐┌───────┐   │
│  │ Shot1 ││ Shot2 ││ Shot3 ││ Shot4 ││ Shot5 ││ Shot6 ││ Shot7 ││ Shot8 │   │
│  │  ✓    ││  ✓    ││  ✓    ││  ●    ││  ○    ││  ○    ││  ○    ││  ○    │   │
│  └───────┘└───────┘└───────┘└───────┘└───────┘└───────┘└───────┘└───────┘   │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Shots Tab

Grid view of all shots with generation status and real-time progress:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  SHOTS                                               12 of 30 complete          │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  SHOT PROGRESS GRID                                                             │
│  ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐             │
│  │ ✓ 1 │ │ ✓ 2 │ │ ✓ 3 │ │ ✓ 4 │ │ ✓ 5 │ │ ✓ 6 │ │ ✓ 7 │ │ ✓ 8 │             │
│  └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘             │
│  ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐             │
│  │ ✓ 9 │ │✓ 10 │ │✓ 11 │ │✓ 12 │ │ ●13 │ │ ○14 │ │ ○15 │ │ ○16 │             │
│  └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘             │
│  ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐             │
│  │ ○17 │ │ ○18 │ │ ○19 │ │ ○20 │ │ ○21 │ │ ○22 │ │ ○23 │ │ ○24 │             │
│  └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘             │
│  ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐                             │
│  │ ○25 │ │ ○26 │ │ ○27 │ │ ○28 │ │ ○29 │ │ ○30 │                             │
│  └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘                             │
│                                                                                 │
│  Legend: ✓ Complete | ● Generating | ○ Pending | ⚠ Warning | ✗ Failed        │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  CURRENTLY GENERATING                                                           │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                           │ │
│  │  Shot 13: act1_scene3_shot2                                              │ │
│  │                                                                           │ │
│  │  ┌────────────────────────────┐                                          │ │
│  │  │                            │   Progress: ████████████░░░░░░ 68%       │ │
│  │  │   [FRAME PREVIEW]          │   Est. 45 seconds remaining              │ │
│  │  │                            │                                          │ │
│  │  │   (generating video...)    │   Motion: Slow dolly forward as Maya    │ │
│  │  │                            │            examines ancient symbols      │ │
│  │  └────────────────────────────┘                                          │ │
│  │                                                                           │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  SELECT A SHOT TO VIEW DETAILS                                                 │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Audio Tab

Audio generation status with waveform previews:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  AUDIO                                                                             │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  DIALOGUE TRACKS                                                                │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ Maya Chen (12 lines)                                          ✓ Complete │ │
│  │ ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬  0:45                        │ │
│  │ Voice: Young adult female, warm, American accent                          │ │
│  │ [Preview All] [Edit Voice Profile]                                        │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ The Guardian (8 lines)                                        ✓ Complete │ │
│  │ ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬  0:28                                     │ │
│  │ Voice: Elderly male, deep, mysterious tone                                │ │
│  │ [Preview All] [Edit Voice Profile]                                        │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  MUSIC TRACKS                                                                   │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ Act 1 - Discovery Theme                                       ✓ Complete │ │
│  │ ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬  1:24                              │ │
│  │ Mood: Wonder, Mystery | Tempo: 72 BPM | Key: D minor                      │ │
│  │ [Preview] [Regenerate] [Edit Prompt]                                       │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ Act 2 - Revelation Theme                                         ● Gen...│ │
│  │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  Est. 2:00                              │ │
│  │ Mood: Tension, Drama | Tempo: 88 BPM | Key: A minor                       │ │
│  │ Progress: 45%                                                              │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  SOUND EFFECTS (24 cues)                                         ✓ Complete    │
│  [View All SFX] [Add Custom SFX]                                               │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Activity Log Tab

Chronological event stream with filtering:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  ACTIVITY LOG                                  Filter: [All Events ▼]          │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  14:32:45  ✓  Shot 12 video complete (QC: 89/100)                    [View]   │
│  14:31:02  ▶  Shot 13 video generation started                                 │
│  14:28:17  ✓  Shot 12 frame generated (QC: 94/100)                    [View]   │
│  14:26:33  ⟳  Shot 12 frame regenerated (attempt 2) - QC passed                │
│  14:25:01  ✗  Shot 12 frame failed QC (score: 62/100)                          │
│             └─ Reason: Character face distortion detected                      │
│             └─ Auto-adjusted prompt: added 'clear facial features'             │
│  14:22:18  ▶  Shot 12 frame generation started                                │
│  14:20:45  ✓  Asset 'Maya formal costume' approved (user)             [View]   │
│  14:18:30  ⟳  Asset 'Maya formal costume' regenerated (user feedback)         │
│  14:15:02  ▶  Phase 5: Video Generation started                                │
│  14:14:58  ✓  Phase 4: Frame Generation complete (12 min)                      │
│  14:12:33  ✓  Shot 11 frame generated (QC: 91/100)                    [View]   │
│  14:08:45  ✓  Shot 10 frame generated (QC: 88/100)                    [View]   │
│  14:05:12  ✓  Shot 9 frame generated (QC: 92/100)                     [View]   │
│  ...                                                                          │
│                                                                                 │
│  [Load More]                                                                    │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Editing Interactions

#### Prompt Editor

When user clicks [Edit] on a prompt:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  Edit Prompt: Shot 5                                                [✕]        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  POSITIVE PROMPT                                                               │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ A medium shot of Maya Chen (28) emerging from the cave entrance into     │ │
│  │ the bioluminescent underground city. Warm golden light illuminates her   │ │
│  │ face as her eyes widen in awe at the sight of towering crystalline       │ │
│  │ structures and flowing waterfalls. The scene captures a moment of pure   │ │
│  │ wonder and discovery. [cursor here]                                       │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  REFERENCE WEIGHTS                                                             │
│  Maya ref:    ████████████████████░░░░  0.85                                 │
│  Cave loc:    ██████████████░░░░░░░░░░  0.70                                 │
│  Style frame: ████████████░░░░░░░░░░░░  0.60                                 │
│                                                                                 │
│  GENERATION PARAMETERS                                                         │
│  Resolution: [1920x1080 ▼]  Duration: [4.5s ▼]  CFG: [7.5]                   │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  CHANGES SUMMARY                                                               │
│  - Modified positive prompt (added description of crystalline structures)     │
│  - Increased Maya reference weight: 0.80 → 0.85                               │
│                                                                                 │
│  [Cancel]                        [Preview Changes]     [Apply & Regenerate]    │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Asset Regeneration Modal

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  Regenerate Asset: Maya Chen - Front Reference                       [✕]        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌──────────────────────────────┐  ┌────────────────────────────────────────┐ │
│  │                              │  │ CURRENT SPECIFICATION                  │ │
│  │                              │  │ ─────────────────────────────────────   │ │
│  │       [CURRENT IMAGE]        │  │ Age: 28                                │ │
│  │                              │  │ Gender: Female                         │ │
│  │                              │  │ Build: Athletic                        │ │
│  │                              │  │ Hair: Dark brown, shoulder-length      │ │
│  │                              │  │ Costume: Tan explorer jacket, cargo    │ │
│  │                              │  │        pants, hiking boots             │ │
│  │                              │  │                                        │ │
│  │                              │  │ QC Score: 92/100                       │ │
│  └──────────────────────────────┘  └────────────────────────────────────────┘ │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  REGENERATION OPTIONS                                                          │
│                                                                                 │
│  ○ Quick feedback (natural language)                                          │
│    ┌─────────────────────────────────────────────────────────────────────┐   │
│    │ E.g., "Make her hair shorter and darker, add a scar on left cheek"  │   │
│    └─────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
│  ○ Edit full prompt                                                            │
│                                                                                 │
│  ○ Upload replacement image                                                    │
│    [Choose File]                                                               │
│                                                                                 │
│  ○ Generate variants (create 3 options to choose from)                        │
│                                                                                 │
│  ─────────────────────────────────────────────────────────────────────────────  │
│                                                                                 │
│  [Cancel]                                           [Regenerate]               │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### States

| State | Appearance |
|-------|------------|
| **Loading** | Skeleton loaders for all content areas |
| **Pipeline Active** | Real-time updates, animated progress indicators |
| **Pipeline Paused** | Status indicator, resume button prominent |
| **Pipeline Complete** | Success banner, export options highlighted |
| **Error** | Error state on affected items, retry options available |
| **Offline** | Warning banner, last known state preserved |

### Navigation

| From | To | Trigger |
|------|-----|---------|
| Dashboard | Chat | "Return to Chat" button |
| Dashboard | Dashboard | Tab navigation within dashboard |
| Any tab | Asset detail | Click on asset thumbnail |
| Any tab | Shot detail | Click on shot in grid |
| Asset detail | Assets tab | Close modal |
| Shot detail | Shots tab | Close modal |

### Mobile Considerations (V2)

On smaller screens:
- Tabbed content stacks vertically
- Right panel moves below main content
- Shot grid wraps to fewer columns
- Activity log shows abbreviated entries


---

# 6. Component Library

## 6.1 Core Components

### ChatMessage

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - type: 'user' | 'ai' | 'system'                 │
│   - content: string | ReactNode                    │
│   - timestamp?: Date                               │
│   - status?: 'sending' | 'sent' | 'error'          │
│   - actions?: ActionButton[]                       │
└─────────────────────────────────────────────────────┘
```

### AssetCard

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - asset: Asset                                    │
│   - status: 'generating' | 'pending' | 'approved'  │
│            | 'failed' | 'regenerating'              │
│   - onApprove: () => void                          │
│   - onRegenerate: (feedback?: string) => void      │
│   - onViewDetails: () => void                      │
└─────────────────────────────────────────────────────┘
```

### ShotThumbnail

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - shotId: string                                  │
│   - status: 'pending' | 'generating' | 'complete'  │
│            | 'warning' | 'failed'                   │
│   - thumbnailUrl?: string                          │
│   - duration?: number                              │
│   - onClick: () => void                            │
└─────────────────────────────────────────────────────┘
```

### ProgressBar

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - value: number (0-100)                          │
│   - variant: 'default' | 'success' | 'warning'     │
│            | 'error' | 'indeterminate'              │
│   - showLabel?: boolean                            │
│   - size?: 'sm' | 'md' | 'lg'                      │
└─────────────────────────────────────────────────────┘
```

### CheckpointCard

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - title: string                                   │
│   - checkpoint: 'brief' | 'assets' | 'script'      │
│   - data: BriefData | AssetGalleryData | ScriptData│
│   - onApprove: () => void                          │
│   - onEdit: (changes: object) => void              │
│   - onRestart: () => void                          │
└─────────────────────────────────────────────────────┘
```

### VideoPlayer

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - src: string                                     │
│   - poster?: string                                │
│   - aspectRatio?: '16:9' | '9:16' | '1:1' | '4:3' │
│   - controls?: boolean                             │
│   - onTimeUpdate?: (time: number) => void          │
│   - onEnded?: () => void                           │
└─────────────────────────────────────────────────────┘
```

### CostMeter

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - currentCost: number                             │
│   - currency?: string                              │
│   - showLabel?: boolean                            │
│   - warningThreshold?: number                      │
└─────────────────────────────────────────────────────┘
```

### NotificationToast

```
┌─────────────────────────────────────────────────────┐
│ Props:                                              │
│   - type: 'info' | 'success' | 'warning' | 'error' │
│   - message: string                                │
│   - duration?: number                              │
│   - action?: { label: string, onClick: () => void }│
│   - onDismiss: () => void                          │
└─────────────────────────────────────────────────────┘
```

## 6.2 Component States Matrix

| Component | Default | Hover | Active | Disabled | Loading | Error |
|-----------|---------|-------|--------|----------|---------|-------|
| Button | Primary bg | Darker bg | Darkest bg | 50% opacity | Spinner | Red bg |
| Input | Border gray | Border primary | Border primary | Gray bg | - | Red border |
| Card | White bg | Subtle shadow | - | - | Skeleton | Red border |
| Thumbnail | Gray border | Ring primary | - | 50% opacity | Spinner | Red badge |
| Badge | Based on type | - | - | 50% opacity | Spinner | Red |

---

# 7. Interaction Patterns

## 7.1 Conversational UI Patterns

### Typing Indicator

```
┌────────────────────────────────┐
│  AI is typing...              │
│  ● ● ● (animated dots)        │
└────────────────────────────────┘
```

- Shows when AI is processing (typically 2-5 seconds)
- Never shows for more than 30 seconds without progress update

### Inline Actions

AI messages can include inline action buttons:

```
┌────────────────────────────────────────────────────────┐
│  I've generated your character references. Would      │
│  you like to review them now?                         │
│                                                        │
│  [Review Assets]  [Continue Later]                    │
└────────────────────────────────────────────────────────┘
```

### Streaming Responses

For longer AI responses, text streams in character-by-character:

```
┌────────────────────────────────────────────────────────┐
│  Great idea! Let me summarize what I understand:       │
│                                                        │
│  Your story follows Maya, a young explorer who| ← cursor│
│                                                        │
└────────────────────────────────────────────────────────┘
```

### Inline Media

Generated assets appear inline in chat:

```
┌────────────────────────────────────────────────────────┐
│  Here's Maya's character reference:                    │
│                                                        │
│  ┌──────────────────────────┐                         │
│  │                          │                         │
│  │    [CHARACTER IMAGE]     │                         │
│  │                          │                         │
│  └──────────────────────────┘                         │
│                                                        │
│  Maya Chen, 28, cartographer                          │
│                                                        │
│  [View Full Size]  [Regenerate]                       │
└────────────────────────────────────────────────────────┘
```

## 7.2 Checkpoint Interaction Pattern

### Blocking Behavior

Checkpoints are **blocking** — the pipeline pauses and waits for user input. The UI clearly indicates this state:

```
┌────────────────────────────────────────────────────────┐
│  ⏸ PAUSED — Your Action Required                       │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  The pipeline is waiting for you to approve the       │
│  generated assets before continuing to video          │
│  generation.                                           │
│                                                        │
│  [Resume Pipeline →]                                   │
└────────────────────────────────────────────────────────┘
```

### Timeout Handling

If a checkpoint is left unresolved for > 24 hours:

```
┌────────────────────────────────────────────────────────┐
│  ⚠ Checkpoint Timeout                                  │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  This project has been waiting for approval for        │
│  2 days. Your generated assets may need to be          │
│  regenerated due to cache expiration.                  │
│                                                        │
│  [Resume & Refresh Assets]  [Archive Project]          │
└────────────────────────────────────────────────────────┘
```

## 7.3 Long Operation Patterns

### Immediate Feedback

When a long operation starts:

```
┌────────────────────────────────────────────────────────┐
│  🎬 Starting Video Generation                          │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  Estimated time: 35-45 minutes                         │
│                                                        │
│  You can:                                              │
│  • Keep this tab open to watch progress                │
│  • Navigate away — we'll notify you                    │
│  • Close browser — we'll email you                     │
│                                                        │
│  [Got it, continue]                                    │
└────────────────────────────────────────────────────────┘
```

### Background Execution

When user navigates away:

```
┌────────────────────────────────────────────────────────┐
│  ✓ Pipeline Running in Background                      │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  Your video is being generated. We'll notify you       │
│  when it's ready for review.                           │
│                                                        │
│  Expected completion: ~2:30 PM EST                     │
│                                                        │
│  [Return to Dashboard]  [Stay & Watch]                 │
└────────────────────────────────────────────────────────┘
```

### Return from Background

When user returns to a running pipeline:

```
┌────────────────────────────────────────────────────────┐
│  🎬 Welcome Back!                                      │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  Your project "The Lost Explorer" is 67% complete.     │
│  Currently: Generating video clips (Shot 12 of 16)    │
│                                                        │
│  Estimated time remaining: ~12 minutes                 │
│                                                        │
│  [View Progress Dashboard]                             │
└────────────────────────────────────────────────────────┘
```

## 7.4 Error Handling Patterns

### Single Asset Failure

```
┌────────────────────────────────────────────────────────┐
│  ⚠ Asset Generation Issue                              │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  One of your character references didn't meet our      │
│  quality standards.                                    │
│                                                        │
│  ┌────────────────┐                                   │
│  │ [FAILED IMAGE] │                                   │
│  │                │                                   │
│  │ The Guardian   │                                   │
│  │ ✗ Failed       │                                   │
│  └────────────────┘                                   │
│                                                        │
│  Issue: Character face appears distorted              │
│                                                        │
│  [Retry with Same Prompt]                              │
│  [Retry with Adjusted Prompt]                          │
│  [Upload Reference Image]                              │
│  [Skip This Asset]                                     │
└────────────────────────────────────────────────────────┘
```

### Pipeline Failure

```
┌────────────────────────────────────────────────────────┐
│  ❌ Pipeline Error                                     │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  The video generation encountered an error during      │
│  Phase 5. This is usually temporary.                   │
│                                                        │
│  Error details:                                        │
│  "API timeout after 3 retry attempts"                 │
│                                                        │
│  Your progress has been saved. You can:                │
│  • Retry from where you left off                       │
│  • Restart the current phase                           │
│  • Contact support for help                            │
│                                                        │
│  [Resume from Checkpoint]  [Contact Support]           │
└────────────────────────────────────────────────────────┘
```

### Graceful Degradation

When non-critical components fail:

```
┌────────────────────────────────────────────────────────┐
│  ⚠️ Limited Functionality                              │
│  ─────────────────────────────────────────────────────  │
│                                                        │
│  Background music generation is temporarily            │
│  unavailable. Your video will be generated without     │
│  music. You can add music later or export now.         │
│                                                        │
│  [Continue Without Music]  [Retry Music Gen]           │
└────────────────────────────────────────────────────────┘
```

---

# 8. States & Edge Cases

## 8.1 Empty States

### Dashboard — No Projects

```
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│    ┌─────────────────────────────────────────────────────────┐    │
│    │                                                         │    │
│    │           🎬 Create Your First Video                    │    │
│    │                                                         │    │
│    │    Turn your ideas into cinematic videos in minutes.    │    │
│    │                                                         │    │
│    │    [  + Create Your First Project  ]                    │    │
│    │                                                         │    │
│    │    ─────────────────────────────────────────────────    │    │
│    │                                                         │    │
│    │    Try one of these ideas:                              │    │
│    │                                                         │    │
│    │    • A 2-minute product explainer for a mobile app     │    │
│    │    • An animated story about a robot learning to feel  │    │
│    │    • A training video for new employee onboarding      │    │
│    │                                                         │    │
│    └─────────────────────────────────────────────────────────┘    │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Chat — Empty Conversation

```
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│    ┌─────────────────────────────────────────────────────────┐    │
│    │                                                         │    │
│    │           👋 Hi, I'm your creative assistant!           │    │
│    │                                                         │    │
│    │    Tell me about the video you want to create.          │    │
│    │    I'll ask a few questions, then generate a complete   │    │
│    │    video for you.                                       │    │
│    │                                                         │    │
│    │    You can describe anything — a story, an explainer,   │    │
│    │    a product demo, or just a vague idea.                │    │
│    │                                                         │    │
│    └─────────────────────────────────────────────────────────┘    │
│                                                                    │
│    [Type your video idea here...                         ] [➤]    │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Filtered View — No Results

```
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│    No completed projects yet                                       │
│                                                                    │
│    Your completed videos will appear here once you finish         │
│    generating them.                                                │
│                                                                    │
│    [View In Progress Projects]                                     │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

## 8.2 Loading States

### Skeleton Loaders

```
┌────────────────────────────────────────────────────────┐
│  ┌────────────────┐                                   │
│  │ ██████████████ │ ← Animated gray pulse             │
│  │ ██████████████ │                                   │
│  │ ████████       │                                   │
│  └────────────────┘                                   │
│  ┌────────────────┐ ┌────────────────┐               │
│  │ ██████████████ │ │ ██████████████ │               │
│  │ ██████████████ │ │ ██████████████ │               │
│  └────────────────┘ └────────────────┘               │
└────────────────────────────────────────────────────────┘
```

### Spinner States

| Context | Spinner Type |
|---------|-------------|
| AI typing | Three animated dots |
| Asset generating | Circular spinner with percentage |
| Pipeline phase | Progress bar with percentage |
| Export rendering | Progress bar with time estimate |

### Optimistic Updates

For instant feedback on user actions:

```
User sends message
    ↓
Message immediately appears in chat (optimistic)
    ↓
AI response streams in
    ↓
If error occurs, message shows error state with retry option
```

## 8.3 Error States

### Network Error

```
┌────────────────────────────────────────────────────────┐
│  ❌ Connection Lost                                     │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  We're having trouble connecting to our servers.       │
│  Your work has been saved locally.                     │
│                                                        │
│  [Retry Connection]                                    │
│                                                        │
│  Last saved: 2 minutes ago                             │
└────────────────────────────────────────────────────────┘
```

### API Quota Exceeded

```
┌────────────────────────────────────────────────────────┐
│  ⚠️ Monthly Quota Reached                               │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  You've reached your video generation limit for this   │
│  billing period.                                       │
│                                                        │
│  Your usage: 47 videos                                 │
│  Your limit: 50 videos                                 │
│                                                        │
│  [Upgrade Plan]  [Wait Until Next Month]               │
└────────────────────────────────────────────────────────┘
```

### Session Timeout

```
┌────────────────────────────────────────────────────────┐
│  🔒 Session Expired                                     │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  For your security, you've been logged out.            │
│  Your project has been saved and will resume when      │
│  you log back in.                                      │
│                                                        │
│  [Log In]                                              │
└────────────────────────────────────────────────────────┘
```

## 8.4 Boundary Cases

### Maximum Duration Exceeded

```
┌────────────────────────────────────────────────────────┐
│  ⚠️ Duration Limit                                     │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  Your story is quite epic! However, the current       │
│  version supports videos up to 5 minutes.             │
│                                                        │
│  Suggested options:                                    │
│  • Split into a 2-part series                         │
│  • Condense the story to fit 5 minutes                │
│  • Upgrade to Pro for 10-minute videos (V2)           │
│                                                        │
│  [Revise Brief]                                        │
└────────────────────────────────────────────────────────┘
```

### Too Many Characters

```
┌────────────────────────────────────────────────────────┐
│  ⚠️ Character Limit                                    │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  Your cast has grown quite large! For optimal         │
│  character consistency, we recommend keeping your     │
│  main cast to 4-5 characters.                         │
│                                                        │
│  Current: 8 characters                                 │
│  Recommended: 5 characters maximum                     │
│                                                        │
│  Would you like to:                                    │
│  • Merge similar characters                           │
│  • Reduce to core cast                                │
│  • Continue with all 8 (may affect consistency)       │
│                                                        │
└────────────────────────────────────────────────────────┘
```

---

# 9. Accessibility & Inclusivity

## 9.1 WCAG 2.1 AA Compliance

### Perceivable

| Requirement | Implementation |
|-------------|----------------|
| 1.1.1 Non-text Content | All images have AI-generated alt text; user can edit |
| 1.2.1 Audio-only/Video-only | Transcripts available for generated dialogue |
| 1.3.1 Info and Relationships | Semantic HTML; proper heading hierarchy |
| 1.4.1 Use of Color | Never color alone to convey information |
| 1.4.3 Contrast (Minimum) | 4.5:1 for text, 3:1 for large text/UI |
| 1.4.4 Resize Text | Functional at 200% zoom |

### Operable

| Requirement | Implementation |
|-------------|----------------|
| 2.1.1 Keyboard | All functionality keyboard accessible |
| 2.1.2 No Keyboard Trap | Focus moves naturally through modals |
| 2.4.1 Bypass Blocks | Skip to main content link |
| 2.4.3 Focus Order | Logical tab order through chat |
| 2.4.7 Focus Visible | Visible focus indicators on all elements |

### Understandable

| Requirement | Implementation |
|-------------|----------------|
| 3.1.1 Language of Page | lang attribute on html |
| 3.2.1 On Focus | No unexpected context changes |
| 3.2.2 On Input | Warning before major actions |
| 3.3.1 Error Identification | Clear error messages with suggestions |

### Robust

| Requirement | Implementation |
|-------------|----------------|
| 4.1.1 Parsing | Valid HTML |
| 4.1.2 Name, Role, Value | ARIA labels on custom components |

## 9.2 Keyboard Navigation

### Global Shortcuts

| Shortcut | Action |
|----------|--------|
| `Cmd/Ctrl + K` | Open command palette / search |
| `Cmd/Ctrl + /` | Open keyboard shortcuts help |
| `Escape` | Close modal / cancel action |
| `?` | Show help panel |

### Chat-Specific Shortcuts

| Shortcut | Action |
|----------|--------|
| `Enter` | Send message |
| `Shift + Enter` | New line in message |
| `↑` (when input empty) | Edit last message |
| `Tab` | Cycle through action buttons |

### Pipeline Dashboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Space` | Pause/resume pipeline monitoring |
| `←` / `→` | Navigate between shots |
| `Enter` | Open selected shot detail |

## 9.3 Screen Reader Support

### Live Region Announcements

```html
<div aria-live="polite" aria-atomic="true">
  <!-- Announces: "Phase 2 complete. Asset gallery ready for review." -->
</div>

<div aria-live="assertive" aria-atomic="true">
  <!-- Announces: "Error generating shot 5. Retry available." -->
</div>
```

### Progress Announcements

| Event | Announcement |
|-------|-------------|
| Phase start | "Phase [name] started. Estimated time: [duration]." |
| Phase complete | "Phase [name] complete." |
| Checkpoint reached | "Your action required. [Checkpoint name] needs approval." |
| Shot generated | "Shot [n] of [total] generated." |
| Pipeline complete | "Video generation complete. Ready for preview." |

### Descriptive Labels

```html
<!-- Asset card -->
<button aria-label="Approve Maya Chen character reference">
  Approve
</button>

<!-- Shot thumbnail -->
<div 
  role="button"
  tabindex="0"
  aria-label="Shot 5: Maya enters the cave. Duration 4 seconds. Status: complete."
>
  <!-- thumbnail -->
</div>
```

## 9.4 Motion & Animation Preferences

### Reduced Motion Support

```css
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

### User Preference Toggle

In Settings > Accessibility:

```
┌────────────────────────────────────────────────────────┐
│  ACCESSIBILITY                                          │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  Reduce motion and animations          [✓]            │
│  High contrast mode                    [ ]            │
│  Large text                            [ ]            │
│  Screen reader optimized               [ ]            │
│                                                        │
└────────────────────────────────────────────────────────┘
```

---

# 10. Responsive Strategy

## 10.1 Breakpoint System

| Breakpoint | Width | Primary Use Case |
|------------|-------|------------------|
| Mobile | < 768px | Secondary (V2) |
| Tablet | 768px - 1023px | Secondary (V2) |
| Desktop | 1024px - 1439px | Primary |
| Large Desktop | ≥ 1440px | Optimal experience |

## 10.2 Desktop Layout (Primary)

### Chat Interface

```
┌──────────────────────────────────────────────────────────────────────┐
│ HEADER (fixed, full width)                                          │
├───────────────────────────────────┬──────────────────────────────────┤
│                                   │                                  │
│     CONVERSATION PANEL (60%)      │    CONTEXT SIDEBAR (40%)         │
│                                   │                                  │
│     - Chat messages               │    - Phase-specific content      │
│     - Input area (fixed bottom)   │    - Asset gallery               │
│                                   │    - Pipeline dashboard          │
│                                   │    - Video player                │
│                                   │                                  │
├───────────────────────────────────┴──────────────────────────────────┤
│ STATUS BAR (during pipeline, fixed bottom)                          │
└──────────────────────────────────────────────────────────────────────┘
```

### Minimum Desktop Width: 1024px

At minimum width:
- Sidebar: 320px fixed
- Chat: Remaining space
- Comfortable reading width maintained

## 10.3 Tablet Layout (V2)

### Portrait Tablet (768px)

```
┌────────────────────────────┐
│ HEADER                     │
├────────────────────────────┤
│                            │
│   CONVERSATION (full)      │
│                            │
│   Sidebar as drawer        │
│   (toggle button in header)│
│                            │
├────────────────────────────┤
│ INPUT AREA                 │
└────────────────────────────┘
```

### Sidebar Drawer (Tablet)

```
┌────────────────────────────┐
│ [←] CONTEXT        [✕]     │
├────────────────────────────┤
│                            │
│   Sidebar content          │
│   slides in from right     │
│                            │
│   - Full asset gallery     │
│   - Pipeline dashboard     │
│   - Video player           │
│                            │
└────────────────────────────┘
```

## 10.4 Mobile Layout (V2)

### Mobile-Specific Adaptations

| Component | Mobile Behavior |
|-----------|-----------------|
| Chat | Full width, larger touch targets |
| Sidebar | Full-screen overlay |
| Asset Gallery | Horizontal scroll or single column |
| Shot Grid | 2-column grid |
| Video Player | Full width, native controls |
| Input | Larger text, voice input prominent |

### Mobile Touch Targets

- Minimum touch target: 44px × 44px
- Button padding increased
- List items taller
- Swipe gestures for common actions

### Mobile-Specific Interactions

| Action | Gesture |
|--------|---------|
| Approve asset | Swipe right |
| Regenerate asset | Swipe left |
| View shot details | Tap |
| Close modal | Swipe down |
| Pull to refresh | Pull down on dashboard |

---

# 11. Design System Foundations

## 11.1 Color System

### Primary Palette

```
Primary (Indigo)
├── 50:  #E0E7FF    Lightest
├── 100: #C7D2FE
├── 200: #A5B4FC
├── 300: #818CF8
├── 400: #6366F1    ← Base
├── 500: #4F46E5
├── 600: #4338CA
├── 700: #3730A3
├── 800: #312E81
└── 900: #1E1B4B    Darkest

Secondary (Purple)
├── 400: #A78BFA    ← Base
└── 500: #8B5CF6
```

### Semantic Colors

```
Success (Green)
├── Light: #D1FAE5    Background
├── Base:  #10B981    Elements
└── Dark:  #047857    Text on light

Warning (Amber)
├── Light: #FEF3C7    Background
├── Base:  #F59E0B    Elements
└── Dark:  #B45309    Text on light

Error (Red)
├── Light: #FEE2E2    Background
├── Base:  #EF4444    Elements
└── Dark:  #B91C1C    Text on light

Info (Blue)
├── Light: #DBEAFE    Background
├── Base:  #3B82F6    Elements
└── Dark:  #1E40AF    Text on light
```

### Neutral Palette

```
Neutral (Zinc)
├── 50:  #FAFAFA    Background
├── 100: #F4F4F5    Subtle background
├── 200: #E4E4E7    Border light
├── 300: #D4D4D8    Border
├── 400: #A1A1AA    Text muted
├── 500: #71717A    Text secondary
├── 600: #52525B    Text primary
├── 700: #3F3F46    Text on light
├── 800: #27272A    Background dark
└── 900: #18181B    Darkest
```

### Dark Mode Palette (V2)

```
Background Hierarchy:
├── Base:    #0A0A0B
├── Surface: #141416
├── Elevated:#1C1C1F
└── Overlay: #242428

Text Hierarchy:
├── Primary:   #FAFAFA
├── Secondary: #A1A1AA
└── Muted:     #71717A
```

## 11.2 Typography

### Font Stack

```css
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 
             Roboto, 'Helvetica Neue', Arial, sans-serif;

--font-mono: 'JetBrains Mono', 'SF Mono', 'Fira Code', 
             Consolas, monospace;
```

### Type Scale

| Level | Size | Weight | Line Height | Use Case |
|-------|------|--------|-------------|----------|
| xs | 12px | 400 | 16px | Captions, metadata |
| sm | 14px | 400 | 20px | Body small, labels |
| base | 16px | 400 | 24px | Body text |
| lg | 18px | 400 | 28px | Body large |
| xl | 20px | 500 | 28px | Heading 4 |
| 2xl | 24px | 600 | 32px | Heading 3 |
| 3xl | 30px | 600 | 36px | Heading 2 |
| 4xl | 36px | 700 | 40px | Heading 1 |
| 5xl | 48px | 700 | 48px | Display |

### Chat Typography

| Element | Size | Weight | Color |
|---------|------|--------|-------|
| User message | 16px | 400 | #FFFFFF |
| AI message | 16px | 400 | #27272A |
| System message | 14px | 400 | #71717A |
| Timestamp | 12px | 400 | #A1A1AA |
| Typing indicator | 14px | 400 | #71717A |

## 11.3 Spacing System

### Base Unit: 4px

```
--space-0:  0
--space-1:  4px     Extra tight
--space-2:  8px     Tight
--space-3:  12px    Compact
--space-4:  16px    Default
--space-5:  20px    Comfortable
--space-6:  24px    Relaxed
--space-8:  32px    Loose
--space-10: 40px    Extra loose
--space-12: 48px    Section gap
--space-16: 64px    Large section gap
--space-20: 80px    Page section gap
--space-24: 96px    Hero spacing
```

### Component Spacing

| Component | Internal Padding | External Margin |
|-----------|-----------------|-----------------|
| Chat bubble | 12px | 4px (between messages) |
| Card | 16px | 16px (between cards) |
| Modal | 24px | N/A |
| Button (sm) | 8px 16px | 8px |
| Button (md) | 12px 24px | 8px |
| Input | 12px 16px | 8px |

## 11.4 Border Radius

```
--radius-none:  0
--radius-sm:    4px     Badges, small buttons
--radius-md:    8px     Buttons, inputs, cards
--radius-lg:    12px    Large cards, modals
--radius-xl:    16px    Panels, hero sections
--radius-2xl:   24px    Feature cards
--radius-full:  9999px  Pills, avatars
```

## 11.5 Shadows

```css
--shadow-sm:   0 1px 2px rgba(0, 0, 0, 0.05);
--shadow-md:   0 4px 6px -1px rgba(0, 0, 0, 0.1),
               0 2px 4px -1px rgba(0, 0, 0, 0.06);
--shadow-lg:   0 10px 15px -3px rgba(0, 0, 0, 0.1),
               0 4px 6px -2px rgba(0, 0, 0, 0.05);
--shadow-xl:   0 20px 25px -5px rgba(0, 0, 0, 0.1),
               0 10px 10px -5px rgba(0, 0, 0, 0.04);
--shadow-inner: inset 0 2px 4px rgba(0, 0, 0, 0.06);
```

## 11.6 Iconography

### Icon Library: Lucide React

### Icon Sizes

| Size | Dimensions | Use Case |
|------|------------|----------|
| xs | 14px | Inline with text |
| sm | 16px | Buttons, small UI |
| md | 20px | Default size |
| lg | 24px | Emphasis |
| xl | 32px | Feature icons |
| 2xl | 48px | Hero icons |

### Common Icons

```
Actions:
├── Plus         New project
├── Send         Send message
├── RefreshCw    Regenerate
├── Check        Approve
├── X            Cancel/close
├── Edit         Edit
└── Trash        Delete

Status:
├── Loader       Loading/generating
├── CheckCircle  Success
├── AlertCircle  Warning
├── XCircle      Error
└── Info         Information

Navigation:
├── ChevronRight Next
├── ChevronLeft  Previous
├── ArrowLeft    Back
├── Menu         Menu toggle
└── ExternalLink Open external

Media:
├── Play         Play video
├── Pause        Pause
├── Volume       Volume
├── Download     Download
└── Share        Share
```

---

# 12. Real-Time Communication

## 12.1 WebSocket Architecture

### Connection Management

```
Client                           Server
  │                                │
  │──── CONNECT ──────────────────→│
  │                                │
  │←─── CONNECTED (session_id) ────│
  │                                │
  │──── SUBSCRIBE project:123 ────→│
  │                                │
  │←─── SUBSCRIBED ────────────────│
  │                                │
  │         [Pipeline events...]   │
  │                                │
  │←─── EVENT: asset_generated ────│
  │                                │
  │←─── EVENT: phase_changed ──────│
  │                                │
  │──── HEARTBEAT ────────────────→│
  │                                │
  │←─── HEARTBEAT_ACK ─────────────│
  │                                │
```

### Reconnection Strategy

```
Connection lost:
  ↓
Wait 1s → Reconnect attempt 1
  ↓ (fail)
Wait 2s → Reconnect attempt 2
  ↓ (fail)
Wait 4s → Reconnect attempt 3
  ↓ (fail)
Show "Reconnecting..." UI
Continue exponential backoff (max 30s)
  ↓
If connected: Resubscribe to channels
  ↓
If failed after 5 min: Show offline mode
```

## 12.2 Event Types

### Pipeline Events

```typescript
interface PipelineEvent {
  type: 'pipeline:started' | 'pipeline:phase_changed' | 
        'pipeline:complete' | 'pipeline:error';
  payload: {
    projectId: string;
    phase?: number;
    progress?: number;
    timestamp: string;
  }
}

// Example: Phase change
{
  type: 'pipeline:phase_changed',
  payload: {
    projectId: 'proj_abc123',
    phase: 5,
    progress: 0,
    timestamp: '2026-02-15T10:30:00Z'
  }
}
```

### Asset Events

```typescript
interface AssetEvent {
  type: 'asset:generated' | 'asset:approved' | 'asset:failed';
  payload: {
    assetId: string;
    assetType: 'character' | 'location' | 'prop' | 'style_frame';
    thumbnailUrl?: string;
    qualityScore?: number;
    error?: string;
  }
}
```

### Shot Events

```typescript
interface ShotEvent {
  type: 'shot:started' | 'shot:frame_complete' | 
        'shot:video_complete' | 'shot:failed';
  payload: {
    shotId: string;
    shotNumber: number;
    totalShots: number;
    thumbnailUrl?: string;
    videoUrl?: string;
    duration?: number;
    error?: string;
  }
}
```

### Checkpoint Events

```typescript
interface CheckpointEvent {
  type: 'checkpoint:reached';
  payload: {
    checkpointId: 'brief_approval' | 'asset_approval' | 'script_review';
    projectId: string;
    data: object;
  }
}
```

## 12.3 UI Update Strategy

### Debouncing

- Asset thumbnails: Batch update every 500ms
- Shot grid: Update immediately for each event
- Progress bars: Update immediately
- Cost meter: Update every 5 seconds

### Optimistic Updates

| Action | Optimistic Behavior |
|--------|---------------------|
| Send message | Show immediately in chat |
| Approve asset | Mark approved instantly |
| Regenerate | Mark regenerating instantly |
| Start pipeline | Show pipeline UI immediately |

### Conflict Resolution

```
Optimistic update made
    ↓
Server response received
    ↓
Compare timestamps
    ↓
If server is newer: Use server state
If client is newer: Keep optimistic, retry sync
```

---

# 13. Performance & Feedback

## 13.1 Performance Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| Time to First Meaningful Paint | < 1.5s | Lighthouse |
| Time to Interactive | < 3s | Lighthouse |
| Chat input response | < 100ms | Interaction timing |
| Sidebar content swap | < 200ms | Interaction timing |
| Video player load | < 2s | Asset timing |
| WebSocket connection | < 500ms | Network timing |

## 13.2 Loading Strategies

### Code Splitting

```javascript
// Lazy load heavy components
const VideoPlayer = lazy(() => import('./VideoPlayer'));
const AssetGallery = lazy(() => import('./AssetGallery'));
const ExportModal = lazy(() => import('./ExportModal'));
```

### Image Optimization

- Thumbnails: WebP, max 400px width
- Character references: WebP, max 800px width
- Lazy load images below fold
- Blur-up placeholder for images

### WebSocket Optimization

- Binary protocol for large payloads
- Delta updates for shot grid (only changed items)
- Compression for large events

## 13.3 Feedback Patterns

### Immediate Feedback

| Action | Feedback |
|--------|----------|
| Click button | Ripple effect + state change |
| Send message | Message appears instantly |
| Start generation | Pipeline UI appears instantly |
| Approve asset | Green checkmark animation |

### Progress Feedback

| Duration | Feedback Type |
|----------|---------------|
| < 2s | Spinner |
| 2-10s | Progress bar with percentage |
| 10s-2min | Progress bar + time estimate |
| > 2min | Background notification option |

### Success Feedback

```
┌────────────────────────────────────────────────────────┐
│  ✅ Video Complete!                                    │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  Your video "The Lost Explorer" is ready to preview   │
│  and download.                                         │
│                                                        │
│  [Preview Video]  [Download Now]                       │
│                                                        │
└────────────────────────────────────────────────────────┘
```

---

# 14. Animation & Micro-interactions

## 14.1 Animation Library: Framer Motion

### Transition Presets

```javascript
const transitions = {
  fast: { duration: 0.15, ease: 'easeOut' },
  normal: { duration: 0.25, ease: 'easeOut' },
  slow: { duration: 0.4, ease: 'easeOut' },
  spring: { type: 'spring', stiffness: 300, damping: 30 },
  bounce: { type: 'spring', stiffness: 400, damping: 15 }
};
```

### Animation Patterns

| Element | Animation | Trigger |
|---------|-----------|---------|
| Chat message | Fade up + slide | On appear |
| Typing indicator | Fade in | On start |
| Asset card | Scale up | On hover |
| Approve checkmark | Scale + fade | On approve |
| Progress bar | Width transition | On progress |
| Modal | Fade + scale | On open |
| Toast | Slide in from top | On appear |

### Chat Message Animation

```javascript
const messageVariants = {
  hidden: { opacity: 0, y: 20 },
  visible: { 
    opacity: 1, 
    y: 0,
    transition: { duration: 0.3, ease: 'easeOut' }
  },
  exit: { 
    opacity: 0,
    transition: { duration: 0.15 }
  }
};
```

### Typing Indicator Animation

```javascript
const dotVariants = {
  animate: {
    y: [0, -5, 0],
    transition: {
      duration: 0.6,
      repeat: Infinity,
      ease: 'easeInOut'
    }
  }
};

// Staggered dots
<motion.span variants={dotVariants} animate="animate" style={{ delay: 0 }}>●</motion.span>
<motion.span variants={dotVariants} animate="animate" style={{ delay: 0.2 }}>●</motion.span>
<motion.span variants={dotVariants} animate="animate" style={{ delay: 0.4 }}>●</motion.span>
```

## 14.2 Micro-interactions

### Button Hover

```
Default → Hover → Active → Disabled

1. Background darkens (10%)
2. Slight scale up (1.02)
3. Shadow intensifies
4. Cursor changes to pointer
```

### Asset Card Hover

```
1. Card lifts (translateY -4px)
2. Shadow deepens
3. Border color changes to primary
4. Action buttons fade in
```

### Progress Bar

```
1. Width animates to new value
2. Color pulses slightly
3. Percentage updates with count-up animation
```

### Shot Thumbnail Complete

```
1. Thumbnail fades in
2. Green checkmark scales up
3. Duration badge slides in from bottom
```

---

# 15. Copy & Tone of Voice

## 15.1 Brand Voice

### Attributes

| Attribute | Description |
|-----------|-------------|
| **Helpful** | Proactively guides without being pushy |
| **Clear** | Plain language, no jargon |
| **Encouraging** | Celebrates progress and completion |
| **Patient** | Never rushes the user |
| **Creative** | Speaks in narrative, not technical terms |

### Voice Examples

| Context | ❌ Don't | ✅ Do |
|---------|----------|-------|
| Phase start | "Initiating Phase 2 asset generation module" | "I'm now creating your visual references..." |
| Error | "Error 500: Internal server error" | "Something went wrong on our end. Let me try that again." |
| Checkpoint | "User approval required for checkpoint 2" | "Take a look at your character designs before we continue" |
| Progress | "Phase 5: 67% complete" | "Almost there! 11 of 16 shots generated." |
| Success | "Export successful. File ready for download." | "Your video is ready! 🎬 Download it now or share a link." |

## 15.2 UI Copy Guidelines

### Button Labels

| Pattern | Example |
|---------|---------|
| Action-first | "Create Project", "Generate Video", "Download" |
| Verb + Object | "Approve Assets", "Review Brief", "Export Video" |
| State-based | "Continue", "Resume", "Retry" |

### Empty State Headlines

| Context | Headline |
|---------|----------|
| No projects | "Create your first video" |
| No messages | "Start a conversation" |
| No assets | "Generating your visual library..." |
| No shots | "Waiting to start generation" |

### Error Messages

| Error Type | Message |
|------------|---------|
| Network | "Can't connect right now. Retrying automatically..." |
| Timeout | "This is taking longer than expected. Don't worry, your progress is saved." |
| Quota | "You've reached your monthly limit. Upgrade for more videos." |
| Generic | "Something went wrong. Please try again." |

### Confirmation Dialogs

```
┌────────────────────────────────────────────────────────┐
│  Start Over?                                           │
│  ────────────────────────────────────────────────────  │
│                                                        │
│  This will clear your current conversation and         │
│  start a new project. Your progress won't be saved.    │
│                                                        │
│  [Cancel]                    [Start Over]              │
└────────────────────────────────────────────────────────┘
```

## 15.3 Conversation Scripts

### Greeting (Empty Chat)

```
"Hi! I'm your creative assistant. Tell me about the video 
you want to create, and I'll help bring it to life.

You can share as much or as little detail as you'd like — 
I'll ask questions to fill in the gaps."
```

### Clarifying Questions

```
"Great start! I have a couple of questions to help me 
understand your vision better:

1. What's the tone you're going for — playful and light, 
   or more serious and dramatic?

2. Who is your main character? Tell me a bit about them."
```

### Brief Presentation

```
"I've put together a creative brief based on our conversation.
Take a look and let me know if you'd like to change anything
before we start production."
```

### Asset Review Prompt

```
"Your visual references are ready! I've created character 
designs, environments, and props based on the brief.

Please review each one — you can approve everything at once
or ask me to regenerate anything that doesn't match your vision."
```

### Pipeline Complete

```
"🎉 Your video is complete!

'The Lost Explorer' — 3 minutes 12 seconds

Preview it below, then download it in your preferred format.
If anything needs adjusting, just let me know!"
```

---

# Appendix A: Component Inventory

| Component | Category | File |
|-----------|----------|------|
| Button | Input | `/components/Button.tsx` |
| IconButton | Input | `/components/IconButton.tsx` |
| Input | Input | `/components/Input.tsx` |
| Textarea | Input | `/components/Textarea.tsx` |
| Select | Input | `/components/Select.tsx` |
| Checkbox | Input | `/components/Checkbox.tsx` |
| Radio | Input | `/components/Radio.tsx` |
| Toggle | Input | `/components/Toggle.tsx` |
| ChatMessage | Chat | `/components/Chat/Message.tsx` |
| ChatInput | Chat | `/components/Chat/Input.tsx` |
| TypingIndicator | Chat | `/components/Chat/TypingIndicator.tsx` |
| AssetCard | Asset | `/components/Asset/Card.tsx` |
| AssetGallery | Asset | `/components/Asset/Gallery.tsx` |
| AssetDetailModal | Asset | `/components/Asset/DetailModal.tsx` |
| ShotThumbnail | Shot | `/components/Shot/Thumbnail.tsx` |
| ShotGrid | Shot | `/components/Shot/Grid.tsx` |
| ShotDetailModal | Shot | `/components/Shot/DetailModal.tsx` |
| ProgressBar | Progress | `/components/Progress/Bar.tsx` |
| PhaseTimeline | Progress | `/components/Progress/PhaseTimeline.tsx` |
| CostMeter | Progress | `/components/Progress/CostMeter.tsx` |
| CheckpointCard | Checkpoint | `/components/Checkpoint/Card.tsx` |
| BriefReview | Checkpoint | `/components/Checkpoint/BriefReview.tsx` |
| VideoPlayer | Media | `/components/Media/VideoPlayer.tsx` |
| ExportModal | Export | `/components/Export/Modal.tsx` |
| ExportProgress | Export | `/components/Export/Progress.tsx` |
| Toast | Feedback | `/components/Feedback/Toast.tsx` |
| Modal | Layout | `/components/Layout/Modal.tsx` |
| Drawer | Layout | `/components/Layout/Drawer.tsx` |
| Sidebar | Layout | `/components/Layout/Sidebar.tsx` |
| Header | Layout | `/components/Layout/Header.tsx` |
| Card | Layout | `/components/Layout/Card.tsx` |
| EmptyState | States | `/components/States/EmptyState.tsx` |
| ErrorState | States | `/components/States/ErrorState.tsx` |
| LoadingState | States | `/components/States/LoadingState.tsx` |

---

# Appendix B: Design Tokens

```css
:root {
  /* Colors */
  --color-primary: #6366F1;
  --color-primary-hover: #4F46E5;
  --color-secondary: #8B5CF6;
  --color-success: #10B981;
  --color-warning: #F59E0B;
  --color-error: #EF4444;
  --color-info: #3B82F6;
  
  /* Typography */
  --font-sans: 'Inter', sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
  
  /* Spacing */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-6: 24px;
  --space-8: 32px;
  --space-12: 48px;
  
  /* Radius */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-xl: 16px;
  
  /* Shadows */
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.05);
  --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  
  /* Animation */
  --duration-fast: 150ms;
  --duration-normal: 250ms;
  --duration-slow: 400ms;
  --ease-out: cubic-bezier(0.4, 0, 0.2, 1);
  --ease-in-out: cubic-bezier(0.4, 0, 0.2, 1);
  
  /* Layout */
  --sidebar-width: 400px;
  --header-height: 64px;
  --input-height: 48px;
  --max-content-width: 1440px;
}
```

---

# Appendix C: Accessibility Checklist

- [ ] All images have descriptive alt text
- [ ] Color contrast ratio ≥ 4.5:1 for text
- [ ] Focus indicators visible on all interactive elements
- [ ] Keyboard navigation works for all features
- [ ] Screen reader announces all dynamic content
- [ ] No information conveyed by color alone
- [ ] Form inputs have associated labels
- [ ] Error messages are associated with inputs
- [ ] Modals trap focus appropriately
- [ ] Skip links provided for main content
- [ ] Reduced motion preference respected
- [ ] Touch targets minimum 44×44px

---

# Appendix D: Browser Support

| Browser | Version | Support Level |
|---------|---------|---------------|
| Chrome | Last 2 versions | Full |
| Safari | Last 2 versions | Full |
| Firefox | Last 2 versions | Full |
| Edge | Last 2 versions | Full |
| Safari iOS | Last 2 versions | Full (V2) |
| Chrome Android | Last 2 versions | Full (V2) |

---

*Document Version: 1.0*
*Last Updated: February 2026*
*Authors: Madnis Media Design Team*
