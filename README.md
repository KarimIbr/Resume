# Karim Ibrahim - Personal Portfolio Website

A clean, modern, and responsive personal portfolio website. This website showcases my professional experience, projects, current activities, and provides access to my resume.

## Features

- Modern, responsive design
- Sections for About, Projects, Current Work, and Resume
- Mobile-friendly navigation
- Smooth scrolling
- Social media links

## Structure

- **index.html** - Home page
- **about/**, **skills/**, **projects/**, **experience/**, **resume/**, **contact/** - Clean URL page folders, each containing an `index.html`
- **css/site.css** - Shared styling, day and night colours
- **js/boot.js** - Sets the theme and language before the first paint
- **js/components.js** - Shared navigation and footer components
- **js/main.js** - Language switch, theme, menu, project filter, contact form
- **js/street.js** - Shows the 3D street (three.js from a CDN)
- **models/** - The street's shape (`.glb`) and its baked day and night light (`.webp`)
- **blender/street.py** - Builds and bakes the street: `blender --background --python blender/street.py -- street` (or `-- shops`)
- **img/** - Directory for images
- **Karim-Ibrahim-Resume.pdf** - Resume file

## Getting Started

1. Clone this repository
2. Personalize the content in index.html with your information
3. Replace placeholder images with your own images
4. Update social media links and contact information
5. Deploy to your preferred hosting platform

## Languages

Pages are written in English, `/websites/` in Dutch. The other language sits next to the text in `data-nl` or `data-en`, so change both when you edit a text.

## URLs

The site uses directory-based clean URLs for static hosting:

- `/about/`
- `/skills/`
- `/projects/`
- `/experience/`
- `/resume/`
- `/contact/`
- `/websites/`

## Customization

You can easily customize this website by:

- Changing the color scheme in the CSS variables
- Adding more sections as needed
- Incorporating additional projects
- Updating the resume PDF file
