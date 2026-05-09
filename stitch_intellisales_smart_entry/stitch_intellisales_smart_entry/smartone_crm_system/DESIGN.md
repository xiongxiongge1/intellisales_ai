---
name: SmartOne CRM System
colors:
  surface: '#f9f9ff'
  surface-dim: '#d7dae5'
  surface-bright: '#f9f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f1f3ff'
  surface-container: '#ebedf9'
  surface-container-high: '#e5e8f3'
  surface-container-highest: '#dfe2ed'
  on-surface: '#181c23'
  on-surface-variant: '#404753'
  inverse-surface: '#2c3039'
  inverse-on-surface: '#eef0fc'
  outline: '#707785'
  outline-variant: '#c0c7d5'
  surface-tint: '#0060ab'
  primary: '#005da7'
  on-primary: '#ffffff'
  primary-container: '#0076d1'
  on-primary-container: '#fdfcff'
  inverse-primary: '#a3c9ff'
  secondary: '#0053cf'
  on-secondary: '#ffffff'
  secondary-container: '#2e6cee'
  on-secondary-container: '#fefcff'
  tertiary: '#505e67'
  on-tertiary: '#ffffff'
  tertiary-container: '#697680'
  on-tertiary-container: '#fcfcff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d3e3ff'
  primary-fixed-dim: '#a3c9ff'
  on-primary-fixed: '#001c39'
  on-primary-fixed-variant: '#004883'
  secondary-fixed: '#dae2ff'
  secondary-fixed-dim: '#b2c5ff'
  on-secondary-fixed: '#001848'
  on-secondary-fixed-variant: '#003fa3'
  tertiary-fixed: '#d6e4ef'
  tertiary-fixed-dim: '#bac8d3'
  on-tertiary-fixed: '#101d25'
  on-tertiary-fixed-variant: '#3b4851'
  background: '#f9f9ff'
  on-background: '#181c23'
  surface-variant: '#dfe2ed'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  headline-sm:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 22px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.05em
  label-sm:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '400'
    lineHeight: 14px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  unit: 4px
  margin-page: 16px
  gutter-card: 12px
  padding-element: 8px
  stack-sm: 4px
  stack-md: 12px
  stack-lg: 24px
---

## Brand & Style

The design system is engineered for the high-velocity environment of sales professionals. It prioritizes data clarity, rapid task completion, and a sense of institutional reliability. The aesthetic follows a **Corporate / Modern** style—distilled to its essential functional elements to minimize cognitive load while maintaining a premium, polished feel.

The interface leverages expansive white space to reduce visual noise, ensuring that critical CRM data remains the focal point. By balancing utility with a sophisticated "Pro" aesthetic, the design system fosters trust and efficiency, positioning the product as an indispensable tool rather than just another utility.

## Colors

The palette is anchored by a vibrant **Action Blue**, specifically chosen for its high visibility and professional association. This primary color is used exclusively for interactive elements and key brand touchpoints. 

To provide depth without clutter, the system uses a tiered neutral palette:
- **Backgrounds:** A soft, cool gray application background differentiates the workspace from interactive surfaces.
- **Surfaces:** Pure white cards create a "lifted" effect against the gray backdrop.
- **Typography:** High-contrast dark grays ensure maximum legibility for dense client data and activity logs, avoiding pure black to reduce eye strain during long-term use.

## Typography

The design system utilizes **Inter** as its primary typeface to ensure exceptional clarity on mobile screens. The hierarchy is structured to guide the user's eye from high-level metrics down to granular lead details.

For Chinese character support (PingFang SC), the weights and line heights are optimized to maintain a consistent density with the Latin glyphs. Headlines use a semi-bold weight to establish strong landmarks, while body text maintains a generous line height to prevent the "wall of text" effect common in data-heavy CRM applications. Labels are used sparingly for metadata and secondary status indicators.

## Layout & Spacing

This design system employs a **fluid grid** optimized for mobile mini-program viewports. The layout logic is based on an 8px rhythmic grid, ensuring consistent vertical and horizontal pacing.

- **Margins:** A standard 16px lateral margin keeps content safe from screen edges.
- **Card Padding:** Content within cards uses a 12px or 16px internal padding to maintain a spacious, breathable feel.
- **Sectioning:** Distinct modules (e.g., Sales Pipeline, Contact Lists) are separated by 24px vertical stacks to clearly define content boundaries.
- **Touch Targets:** All interactive elements maintain a minimum height of 44px to accommodate mobile interactions.

## Elevation & Depth

Hierarchy is communicated through a combination of **Tonal Layering** and **Ambient Shadows**. 

The base application layer sits at the lowest elevation. Cards containing data modules are elevated using a two-part approach:
1. **Physical Separation:** Cards use a white background against the light gray app background.
2. **Subtle Depth:** A soft, diffused shadow (0px 4px 12px rgba(0, 0, 0, 0.05)) is applied to active cards to suggest interactability.

Modal overlays and bottom sheets occupy the highest elevation, using a backdrop blur (10px) to maintain context while focusing the user's attention on the task at hand.

## Shapes

The shape language of the design system balances professional rigor with modern approachability. A standard **8px (Soft)** radius is used for primary UI containers and input fields, while larger components like dashboard cards utilize a **12px (Rounded)** radius.

Search bars and status chips use fully rounded (pill-shaped) ends to distinguish them from structural data containers. This varied rounding strategy creates a clear visual distinction between information (rectangular) and action (pill-shaped).

## Components

### Buttons
- **Primary:** Solid #0091FF background with white text. High-contrast and full-width for primary actions like "Save Contact" or "Submit Lead."
- **Secondary:** Outlined with a 1px border in primary blue or a light blue ghost background (#E6F4FF).

### Cards
- Standard data containers with an 8px-12px corner radius and a subtle shadow. 
- Headers within cards should use `headline-sm` with a divider line separating the header from the content.

### Input Fields
- Clean, 44px tall containers with a light gray border (#E5E6EB). 
- Active states feature a 1px #0091FF border and a soft blue glow.

### Chips & Tags
- Used for lead status (e.g., "In Progress," "Closed"). 
- These use a desaturated background color with high-contrast text for high scannability without being distracting.

### Lists
- High-density lists for contacts or tasks. 
- Each list item should be separated by a hairline divider (#F2F3F5) and feature a 16px padding to ensure touch accuracy.

### Navigation
- A bottom tab bar with clean line icons and 12px labels for quick switching between Dashboard, CRM, Tasks, and Profile.