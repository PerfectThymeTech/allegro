# Journey inputs and results

No persistent data or schema changes. The tools and journey projects each
use their own manifest, Python version and lock; the journey also consumes
both local application packages. Project environments are disposable.
Missing or inconsistent required inputs block success. Only the existing
job result goes to `Project checks`, never an environment or a saved verdict.
