# KI-Check User Interface Screenshots

This document showcases the key user interfaces and features of the KI-Check application.

## Landing Page

**Purpose:** Entry point for all users. Introduces the value proposition and provides quick-start options.

![Landing Page](screenshots/landing-page.png)

**Key Elements:**
- Clear headline: "You've already become a doctor. Let's help you become one here too."
- Subheading explaining KI-Check as an accompaniment (not another form)
- **Start my roadmap** CTA - Initiates the personalized roadmap workflow
- **Review a document** CTA - Opens the document review pipeline
- Trust badge: "No account needed. Takes 3 minutes."
- Visual illustration of the application (clipboard with checkmark)
- Navigation menu (How it works, Features, For whom, Privacy)

**Navigation:** This page serves as the hub. All subsequent pages are accessible from here.

---

## Document Review Interface (`/app`)

**Purpose:** Core feature for verifying formal document compliance against German approbation requirements.

![Document Review Interface](screenshots/document-review.png)

**Key Elements:**
- **Drag-and-drop upload zone** - Accepts PDF, PNG, JPG, DOCX formats
- **18-slot document carousel** - One slot for each required document type
- **Smart classification** - Automatically suggests document type based on content
- **Progress indicator** - Visual showing completion status (e.g., 12/18 documents)
- **Upload history** - Recently uploaded documents for quick re-upload

### Document Assessment View

![Document Assessment Results](screenshots/document-assessment.png)

**Key Elements:**
- **Traffic-light verdict:**
  - 🟢 **GREEN** - Formal requirements met, document approved
  - 🟡 **YELLOW** - Minor issues detected, document acceptable with clarification
  - 🔴 **RED** - Critical formal defects, document rejected or requires resubmission
- **Issue details** - Line-by-line breakdown of detected formal problems
  - Missing signature
  - Uncertified copy (should be certified)
  - Missing apostille
  - Document expired or nearly expired
  - Wrong document type detected
  - Translation issues (for non-German documents)
- **Actionable tips** - German-language guidance on how to resolve each issue
- **Extraction summary** - Key information extracted from the document
- **Next steps** - Recommendations for fixing issues or proceeding

**Real-time feedback:** As users upload documents, the interface provides immediate visual feedback without requiring manual form submission.

---

## Bilingual AI Concierge (Chat Assistant)

**Purpose:** Contextual support available throughout the application for common questions and guidance.

![Chat Assistant - Floating Panel](screenshots/chat-interface.png)

**Key Elements:**
- **Floating chat bubble** - Always accessible in bottom-right corner
- **Minimizable panel** - Can be collapsed to avoid distraction
- **Conversation history** - Previous messages remain visible for context
- **Typed messages** - User questions appear in distinct visual style
- **AI responses** - Multi-stage processing with visible status
- **Inline terminology** - German official terms highlighted with explanations
- **Prompt injection protection** - Jailbreak guard active (not visible to user)

### Chat Features

**Multi-stage pipeline visible to user:**
1. **Intent detection** - "Understanding your question..."
2. **Knowledge retrieval** - "Searching relevant information..."
3. **Response generation** - "Composing response..."
4. **Streaming output** - Message appears word-by-word for natural interaction

**Example conversations:**
- "What documents do I need to submit for X country?"
- "My degree was from [country], what's the process?"
- "How do I get an apostille?"
- "What does 'certified copy' mean?" → Followed by German translation explanation
- "Can I submit documents from my country's embassy?"

**Handoff to Roadmap:** Users can say "Create a roadmap for me" and transition directly to the roadmap feature.

---

## Personalized Roadmap (`/roadmap.html`)

**Purpose:** Step-by-step action plan tailored to the user's specific situation (country, Bundesland, German language level).

![Roadmap Intake Form](screenshots/roadmap-intake.png)

**Key Elements:**
- **Country selection** - Dropdown with 180+ countries
- **Bundesland selection** - 16 German states, each with unique requirements
- **German language level** - Self-assessment (A1, A2, B1, B2, C1, C2) with examples
- **Submit button** - Generates personalized roadmap

### Generated Roadmap View

![Personalized Roadmap](screenshots/roadmap-generated.png)

**Key Elements:**
- **Timeline visualization** - Estimated duration (e.g., 6-12 months)
- **Phase breakdown** - Logical grouping of steps (Document gathering, Submissions, Waiting period, etc.)
- **Sequential steps** - Numbered list with:
  - Action description
  - Responsible party (you, government office, etc.)
  - Estimated duration
  - Dependencies (steps that must be completed first)
  - Links to external resources
- **Progress tracking** - Checkbox system to mark completed steps
- **Expandable details** - Click to reveal:
  - Which documents are needed for this step
  - Form URLs (state-specific)
  - Contact information for relevant offices
  - Common pitfalls
- **LLM-powered summary** - Optional AI-generated narrative explaining the overall process

### Roadmap Customization

**Dynamic adjustments based on:**
- Country of origin (affects required documents, translations needed)
- Current Bundesland (affects processing times, specific forms, contact offices)
- German language level (affects study recommendations, exam requirements)
- Special circumstances (doctor in emergency care, specialty-specific pathways)

---

## Submission Kit (`/submission.html`)

**Purpose:** Compile a complete, ready-to-mail submission package with all required documents, forms, and cover letters.

![Submission Kit Dashboard](screenshots/submission-kit.png)

**Key Elements:**
- **Checklist system** - All 18 document slots with status indicators
- **Progress bar** - Overall submission readiness percentage
- **Envelope configuration** - Select recipient office (country-specific or Bundesland-specific)
- **Multi-step wizard** - Guided process for building the submission

### Form Auto-fill Interface

![Form Auto-fill Editor](screenshots/form-autofill.png)

**Key Elements:**
- **Antrag PDF editor** - Interactive form field mapping
- **Personal information pre-population** - Name, address, birthdate, etc.
- **Auto-fill capabilities:**
  - Applicant name (extracted from ID/Reisepass)
  - Current qualifications (extracted from diploma/certificate)
  - Work experience dates (extracted from Arbeitszeugnis)
  - Language level (from test results)
- **Manual override** - Users can edit any field
- **Real-time PDF preview** - See how form looks as you edit
- **Save as** - Export as PDF ready to print and sign

### Cover Letter (Anschreiben) Builder

![Cover Letter Template Builder](screenshots/anschreiben-builder.png)

**Key Elements:**
- **Template selection** - Pre-written templates for different scenarios
- **Dynamic personalization** - Auto-fill applicant name, qualifications, country, etc.
- **Field customization** - Edit any section (greeting, body, closing)
- **German language check** - Ensures professional German terminology
- **Export options:**
  - PDF (ready to print)
  - DOCX (editable in Word)
  - Plain text (for email)

### Envelope & Checklist

![Submission Envelope Checklist](screenshots/envelope-checklist.png)

**Key Elements:**
- **Document checklist** - 18 items with verification status
- **Envelope address** - State-specific or country-specific mailing address
- **Postage information** - Recommended shipping method (registered mail, courier, etc.)
- **Timeline** - When to expect decision/acknowledgment
- **Printable checklist** - Physical checklist to include in envelope
- **Backup copies reminder** - Suggestion to keep copies for personal records
