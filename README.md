# PhotoStrip

PhotoStrip inspects original scans of fixed-format contact proofs. It shows two equal paper windows, stores the selected original crop and lets a user download its exact raster. Original pixels missing in the chosen window remain transparent in the cut. A source register can carry independently marked subjects and photographed reference tags. [The Library of Congress describes contact sheets and their use in identifying photographs.](https://loc.gov/duplicationservices/glossary/)

Run `docker compose up --build -d` here and visit `http://127.0.0.1:8227`. Open **Contact sheet P-5**, load the exercise positions in **Contact proof crop ledger**, choose a paper window and **Save finding**. Use **Download paper cut** from the saved detail. Select an aligned repeat and use the actual record under **Saved contact proof** in **Contact proof repeat**. The independent **Margin register ledger** and **Margin register repeat** measure and reopen original margin marks.

The P-5 contact proofs are procedural. Upload PNG, TIFF, JPEG or WebP scans of at most 1024 pixels on each side and 750,000 pixels in total, with an optional original support mask. Paper dimensions use the capture's stated spacing. The crop preserves native sample positions and original pixel dimensions. No printer calibration is applied.

The general original-image viewer, generic photometry, review and exchange share code with ThinBench. Native contact proof cuts, registered original ranges, paper margin marks and the P-5 demo are original to PhotoStrip.
