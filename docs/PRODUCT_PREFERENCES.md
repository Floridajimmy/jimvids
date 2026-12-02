# JimVids Product Preferences

Gathered from direct user instructions and the retrieved user knowledge.

The user explicitly runs LTX 2.5 through the native CLI on their RTX 3090, and emphatically rejects LTX 2.3 and WAN. The native path must stay the default render engine, with ComfyUI kept optional.

Intro scenes are a top quality priority. The user reports that current intros are weak and wants genuinely cinematic intro scenes. Scene 1 of every generated script should be treated as a cinematic hook with its own visual prompt crafted for drama, a pattern-interrupt opening sentence, and a question or statement that pulls the viewer in within five seconds. The system should additionally offer pre-made intro style presets and a custom intro prompt field so the creator can describe the opening scene in their own words.

Scripts should follow the user's documented best practices: short punchy sentences, pattern interrupts at regular intervals, a compelling call to action ending rather than a generic subscribe prompt, and visuals that change frequently so engagement stays high.

Rendering infrastructure: the RunPod serverless endpoint (`1sijg7ymvj08no`) runs on the ADA_80_PRO 80 GB tier and costs nothing while idle; direct AI image generation (diffusers FLUX/SDXL) is available without ComfyUI; and the user can now toggle vertical shorts on or off per job.

Personalization roadmap: the user also wants individuals to be able to record their own voiceovers directly, and to display their photo plus contact information in the bottom-right corner of the video during playback.

## Personalization Requirements (2026-11)
- **Voiceover**: users need the ability to record their own voiceovers (in addition to custom voice file uploads)
- **Watermark**: display the user's photo and contact information in the bottom right corner during video playback
- **Self-representation**: user wants to appear in videos (realistic short films, music videos where the user sings, cartoon versions) — supported via character anchor/face photos + concert mode lip-sync
- **Isolate projects**: each project gets distinct storage, unique ports, working drive is always D:
- **Rebuild preference**: future major versions (v2+) should be built from scratch, not patched on top of v1
