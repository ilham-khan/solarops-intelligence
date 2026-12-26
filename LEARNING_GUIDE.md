# Student implementation and interview guide

This repository is a guided educational starter prepared with external assistance. It provides a working application, not independently authored work by Ilham. A student should claim only their own documented contributions and accurately disclose assistance where required. Use the exercises below to turn it into a genuine learning portfolio.

## Personal contribution checklist

- [ ] Clone the repository and run the pipeline locally. Reproduce the held-out metrics; save a short personal explanation.
- [ ] Modify the simulator to include a new fictional site, and explain how site scaling affects the model.
- [ ] Add a second model (e.g. unregularized LinearRegression or RandomForestRegressor). Compare the same held-out metrics and document why it does or does not improve on ridge.
- [ ] Add one new SQL query and include a screenshot or table of the result.
- [ ] Change the dashboard to show the newly added metric or model and add at least one useful unit test.
- [ ] Verify the GitHub Actions run and website deployment, then record the actual Git commits in your contribution notes.
- [ ] Explain why real customer records and confidential employer datasets must not be uploaded to a public repository.

Suggested contribution note after doing the work:

> I used a guided SolarOps scaffold as a starting point, reproduced the evaluation, implemented [specific changes], verified [specific tests/results], and documented the model assumptions and limitations.

## Interview preparation

1. **What problem does this solve?** It compares measured PV generation with expected energy, detecting unusual underproduction for investigation.
2. **Why predict specific yield rather than kWh directly?** kWh/kWp normalizes installed capacity and lets the model learn environmental effects; multiply the predicted yield by capacity to return kWh.
3. **Why chronological splits?** Random splitting can mix future and past conditions, yielding optimistic estimates. Calibration is isolated from the holdout.
4. **What does ridge regression do?** It penalizes large coefficients with an L2 term; standardized features ensure the penalty is comparable across different feature scales.
5. **How are alerts generated?** A positive relative shortfall above the 99th percentile of calibration residuals raises an alert. It is not proof of hardware failure.
6. **Why do precision and recall differ?** False alerts lower precision; missed actual faults lower recall.
7. **How would you improve this?** Use independent, permissioned PV records, weather and irradiance forecasts, maintenance labels, and validation on unseen sites and seasons.
8. **What are your own contributions?** Answer with your actual commits and reproducible changes, not this scaffold's work.

## CV wording template (after genuine implementation and verification)

**SolarOps Intelligence – Solar PV Analytics and Machine Learning | Personal Portfolio Project**
- Extended and evaluated a guided Python/SQL solar performance prototype, using simulated PV data and chronological training, calibration and holdout sets.
- Implemented [your actual feature or improvement], tested [your actual tests] and documented evaluation results, model limitations and deployment.
- Technologies: Python, NumPy, scikit-learn, SQLite, HTML, CSS, JavaScript, GitHub Pages.

GitHub: https://github.com/ilham-khan/solarops-intelligence
Live demo: https://ilham-khan.github.io/solarops-intelligence/
