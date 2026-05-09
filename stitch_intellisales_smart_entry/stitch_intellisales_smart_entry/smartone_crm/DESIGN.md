---
name: SmartOne CRM
colors:
  surface: '#f8f9ff'
  surface-dim: '#cbdbf5'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e5eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d3e4fe'
  on-surface: '#0b1c30'
  on-surface-variant: '#3f4851'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#6f7883'
  outline-variant: '#bec7d3'
  surface-tint: '#00639a'
  primary: '#00639a'
  on-primary: '#ffffff'
  primary-container: '#009bee'
  on-primary-container: '#002f4d'
  inverse-primary: '#96ccff'
  secondary: '#00639a'
  on-secondary: '#ffffff'
  secondary-container: '#2eaafe'
  on-secondary-container: '#003c61'
  tertiary: '#904d00'
  on-tertiary: '#ffffff'
  tertiary-container: '#dd7b07'
  on-tertiary-container: '#472400'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#cee5ff'
  primary-fixed-dim: '#96ccff'
  on-primary-fixed: '#001d32'
  on-primary-fixed-variant: '#004a75'
  secondary-fixed: '#cee5ff'
  secondary-fixed-dim: '#96ccff'
  on-secondary-fixed: '#001d32'
  on-secondary-fixed-variant: '#004a75'
  tertiary-fixed: '#ffdcc2'
  tertiary-fixed-dim: '#ffb77b'
  on-tertiary-fixed: '#2e1500'
  on-tertiary-fixed-variant: '#6d3900'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  title-sm:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
  label-caps:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.05em
  button:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  base: 4px
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  gutter: 20px
  margin-mobile: 16px
  margin-desktop: 32px
---

## Brand & Style

The design system is engineered for the high-velocity environment of modern customer relationship management. It prioritizes operational efficiency, data density, and professional trust. The brand personality is systematic and dependable, aiming to reduce cognitive load through a clean, card-based architecture.

The visual style follows a **Corporate / Modern** aesthetic. It utilizes a structured hierarchy where information is contained within distinct functional modules. The interface relies on subtle tonal shifts and precise alignment rather than decorative elements, ensuring that the user's focus remains on data analysis and relationship management.

## Colors

The palette is anchored by the core brand blue (#009BEE), which serves as the primary driver for action and brand recognition. This blue is used for primary buttons, active states, and critical navigation highlights to ensure a cohesive identity across the CRM.

- **Primary & Accent:** #009BEE is the singular source of truth for interactive elements and brand presence.
- **Surface & Background:** The system uses a pure white surface for primary content cards, layered over a light grayish-blue background (#F8FAFC) to provide subtle depth and separation.
- **Status Colors:** Standard semantic colors (Green for success, Amber for warnings, Red for errors) should be slightly desaturated to maintain the professional tone of the system.

## Typography

This design system utilizes **Inter** exclusively to leverage its exceptional legibility and systematic feel. The type scale is optimized for data-heavy interfaces where horizontal space is at a premium.

- **Scale:** High-level metrics and page titles use tight tracking and bold weights.
- **Body Text:** Standardized at 14px for optimal balance between readability and information density.
- **Data Labels:** Small, uppercase labels are used for metadata and table headers to provide clear distinction from dynamic user data.

## Layout & Spacing

The system employs a **Fixed Grid** model for desktop views to maintain a structured dashboard feel, transitioning to a fluid layout for mobile devices. 

- **Grid:** A 12-column grid is used for the main content area. Sidebar navigation is fixed at 240px.
- **Card Layout:** Information is grouped into cards with 24px internal padding. Cards are separated by 20px gutters.
- **Rhythm:** An 8px base unit (with 4px increments for tight components) governs all padding and margin decisions to ensure mathematical consistency throughout the UI.

## Elevation & Depth

Hierarchy is established through **Tonal Layers** and extremely soft shadows. 

- **Base Layer:** The application background sits at the lowest level.
- **Surface Layer:** White cards sit on top of the background with a subtle 1px border (#E2E8F0) and a soft, low-opacity shadow (0px 1px 3px rgba(0, 0, 0, 0.05)) to suggest a slight lift.
- **Interactive Layer:** Hover states on interactive cards or buttons may increase shadow depth slightly to provide tactile feedback.
- **Overlay Layer:** Modals and dropdowns use a more pronounced shadow to clearly separate them from the underlying data layers.

## Shapes

The shape language is **Soft**, utilizing small corner radii to maintain a crisp, professional appearance while avoiding the harshness of sharp corners. 

- **Standard Elements:** Buttons, input fields, and small chips use a 0.25rem (4px) radius.
- **Containers:** Large content cards and modals use a 0.5rem (8px) radius to create a container-within-container visual logic that feels intentional and organized.

## Components

### Buttons
Primary buttons use the brand blue (#009BEE) with white text. Secondary buttons use a light blue ghost style or a subtle gray border to maintain hierarchy.

### Input Fields
Inputs feature a 1px border in a neutral gray. On focus, the border transitions to #009BEE with a soft 2px blue glow (ring) to signify activity. Labels are always positioned above the field for clarity.

### Cards
Cards are the primary organizational unit. They must include a consistent header style (18px Semi-bold) and should be used to group related data points or CRM actions.

### Data Tables
Tables are high-density. Row heights are kept tight (40px-48px). Headers use the `label-caps` typography style. Zebra striping is avoided in favor of subtle 1px horizontal dividers.

### Chips & Tags
Status indicators use a "Soft Tag" style: a light background version of the status color with high-contrast text of the same hue (e.g., a "New" tag would have a very pale blue background and #009BEE text).