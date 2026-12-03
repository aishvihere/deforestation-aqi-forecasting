"""Run every experiment and save the results the app displays.

Usage:  python train.py
"""
import json

from src import air_quality, config, data_loader, forest


def run(verbose: bool = True) -> dict:
    config.OUTPUTS.mkdir(parents=True, exist_ok=True)
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    report = {}

    for key, loader in (("tree_loss", data_loader.load_tree_loss),
                        ("carbon", data_loader.load_carbon)):
        long = loader()
        long.to_csv(config.PROCESSED / f"{key}.csv", index=False)
        summary, scores, test, forecast = forest.evaluate(long)
        scores.to_csv(config.OUTPUTS / f"{key}_scores.csv", index=False)
        test.to_csv(config.OUTPUTS / f"{key}_test.csv", index=False)
        forecast.to_csv(config.OUTPUTS / f"{key}_forecast.csv", index=False)
        report[key] = summary
        if verbose:
            print(f"\n=== {key} ===")
            print(scores.sort_values("val_mae").to_string(index=False))
            print(json.dumps(summary, indent=2))

    daily = data_loader.load_aqi()
    daily.to_csv(config.PROCESSED / "delhi_aqi_daily.csv")
    summaries, scores, predictions = air_quality.evaluate(daily)
    scores.to_csv(config.OUTPUTS / "aqi_scores.csv", index=False)
    predictions.to_csv(config.OUTPUTS / "aqi_test.csv", index=False)
    val_start, test_start = air_quality.split_dates(daily)
    report["aqi"] = {"horizons": summaries,
                     "validation_start": str(val_start.date()),
                     "test_start": str(test_start.date()),
                     "last_observed": str(daily["AQI"].last_valid_index().date())}
    if verbose:
        print("\n=== aqi ===")
        print(scores[scores["horizon"] == 1].sort_values("val_rmse").to_string(index=False))
        for s in summaries:
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()})

    (config.OUTPUTS / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    run()
