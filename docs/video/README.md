# The one-minute video

[`docs/assets/twinlock-explained-es.mp4`](../assets/twinlock-explained-es.mp4) explains Twinlock in Spanish to people who decide without reading code. It is HTML rendered to video with [HyperFrames](https://hyperframes.heygen.com): `index.html` is the film and `SPEC.md` its brief.

Every screen in it is the Spanish public demo, and every figure comes from the example bank: 505 connections and 202 that need a new lock (the map); 7 links that break with ML-DSA-87 certificates (the "What if I change it?" page); 45 tasks in 5 waves (`twinlock plan --budget 10`); `atm-switch.example` sent as `machine_1` (`twinlock ask --preview`). When those figures change, make the video again:

```bash
cd web && npx vite preview --mode demo --host 127.0.0.1 --port 8767 &   # the demo, locally
node ../docs/video/screenshots.mjs                                      # writes docs/video/assets/
cd ../docs/video && npx hyperframes render --docker --output ../assets/twinlock-explained-es.mp4
```

It has no sound, so it can autoplay muted; the words are on screen. `assets/` is not kept in git.
