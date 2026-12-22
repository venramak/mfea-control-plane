# Publishing checklist (about 20 minutes)

1. **Create the repository and push** (needs the GitHub CLI, signed in as you):

       gh repo create mfea-control-plane --public --source . --push --description "Open specification, reference gates and evaluation kit for governing enterprise data for AI agents (MFEA 2.0)"

2. **Turn on the demo.** In the repository: Settings → Pages → Source: GitHub Actions. The `demo` workflow publishes `demo/` at `https://<your-user>.github.io/mfea-control-plane/`.

3. **Check the build.** The `check` workflow runs every test on each push. Add its badge to the README once it is green.

4. **Get a DOI.** Sign in to zenodo.org with GitHub, open GitHub settings in Zenodo, switch on this repository, then create a GitHub release tagged `v0.2.0`. Zenodo archives it and issues a DOI. Put the DOI in `CITATION.cff`, in the whitepaper (Appendix H and "What this paper is") and in the demo's footer, then rebuild the demo (`make demo`).

5. **Deposit the whitepaper** on Zenodo as its own record (type: publication / report), linking the software DOI under related identifiers.

6. **Register the study** on OSF Registries using `protocol/preregistration.md`, before any pilot data are seen. Record the frozen commit hash in `protocol/analysis_plan.md`.
