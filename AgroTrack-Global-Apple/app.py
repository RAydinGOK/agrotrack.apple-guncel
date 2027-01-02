from datetime import datetime, date
from pathlib import Path
import joblib
import json
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from db import (init_db, add_batch, add_reading, add_quality, batches_df,
                readings_df, quality_df, save_calibration, calibrations_df)
from shelf_life import train_model, predict_total_days

st.set_page_config(page_title="AgroTrack Global | Apple", page_icon="🍎", layout="wide")
init_db()
MODEL_DIR = Path(__file__).with_name("models")
MODEL_FILE = MODEL_DIR / "apple_model.joblib"
MODEL_META = MODEL_DIR / "apple_model_meta.json"

if "apple_model" not in st.session_state and MODEL_FILE.exists() and MODEL_META.exists():
    try:
        meta = json.loads(MODEL_META.read_text(encoding="utf-8"))
        st.session_state["apple_model"] = joblib.load(MODEL_FILE)
        st.session_state["apple_model_metrics"] = meta["metrics"]
        st.session_state["apple_model_decay_limit"] = float(meta["decay_limit"])
    except Exception:
        st.session_state.pop("apple_model", None)


def invalidate_model():
    """A data change makes the in-memory calibration stale."""
    for key in ("apple_model", "apple_model_metrics", "apple_model_decay_limit"):
        st.session_state.pop(key, None)
    # A model trained on old data must never remain active after new records arrive.
    for path in (MODEL_FILE, MODEL_META):
        path.unlink(missing_ok=True)

st.title("🍎 AgroTrack Global | Apple")
st.caption("Harvest-to-market traceability • Starking apple pilot • Turkey → Global")
st.info("Bu prototip araştırma ve kayıt amaçlıdır. Raf ömrü tahmini, yeterli parti verisiyle kalibre edilmeden gösterilmez; gıda güvenliği veya tüketilebilirlik kararı vermez.")

batches = batches_df()
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Parti oluştur", "Sıcaklık / nem", "Kalite ölçümü", "Raf ömrü analizi", "Verileri dışa aktar"
])

with tab1:
    st.subheader("Yeni Starking elma partisi")
    with st.form("batch_form"):
        c1, c2 = st.columns(2)
        code = c1.text_input("Parti kodu", placeholder="STK-2026-001")
        harvest_day = c2.date_input("Hasat tarihi", value=date.today())
        harvest_time = c2.time_input("Hasat saati", value=datetime.now().time().replace(second=0, microsecond=0))
        harvest = datetime.combine(harvest_day, harvest_time)
        orchard = c1.text_input("Bahçe / üretici kodu")
        maturity = c2.number_input("Olgunluk indeksi (ölçüm yönteminizi not edin)", min_value=0.0, value=None, step=0.1, placeholder="Boş bırakılabilir")
        firmness = c1.number_input("Başlangıç sertliği (ölçüm birimini belirtin)", min_value=0.0, value=None, step=0.1, placeholder="Boş bırakılabilir")
        weight = c2.number_input("Örnek başlangıç ağırlığı (g)", min_value=0.0, value=None, step=1.0, placeholder="Boş bırakılabilir")
        packaging = st.text_input("Ambalaj / kasa bilgisi")
        notes = st.text_area("Notlar")
        submitted = st.form_submit_button("Partiyi kaydet")
        if submitted:
            if not code.strip():
                st.error("Parti kodu zorunludur.")
            else:
                try:
                    add_batch({
                        "batch_code": code.strip(), "variety": "Starking",
                        "harvest_at": harvest.isoformat(), "orchard": orchard,
                        "maturity_index": maturity,
                        "initial_firmness": firmness,
                        "initial_weight_g": weight,
                        "packaging": packaging, "notes": notes
                    })
                    invalidate_model()
                    st.success("Parti kaydedildi.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Kayıt yapılamadı: {e}")

with tab2:
    st.subheader("Sıcaklık ve bağıl nem kaydı")
    if batches.empty:
        st.warning("Önce bir parti oluşturun.")
    else:
        options = {f"{r.batch_code} (ID: {r.id})": int(r.id) for _, r in batches.iterrows()}
        selected = st.selectbox("Parti", list(options.keys()), key="reading_batch")
        with st.form("reading_form"):
            c1, c2, c3 = st.columns(3)
            recorded_day = c1.date_input("Ölçüm tarihi", value=date.today(), key="rd")
            recorded_time = c1.time_input("Ölçüm saati", value=datetime.now().time().replace(second=0, microsecond=0), key="rt")
            recorded = datetime.combine(recorded_day, recorded_time)
            temp = c2.number_input("Sıcaklık (°C)", min_value=-30.0, max_value=60.0, value=3.0, step=0.1)
            rh = c3.number_input("Bağıl nem (%)", min_value=0.0, max_value=100.0, value=90.0, step=1.0)
            stage = st.selectbox("Aşama", ["Soğuk hava deposu", "Paketleme", "Nakliye", "Market"])
            location = st.text_input("Konum / tesis")
            source = st.selectbox("Veri kaynağı", ["manual", "sensor", "csv_import"])
            sensor_id = st.text_input("Sensör kimliği (varsa)")
            ok = st.form_submit_button("Ölçümü kaydet")
            if ok:
                try:
                    add_reading({
                        "batch_id": options[selected], "recorded_at": recorded.isoformat(),
                        "stage": stage, "temperature_c": temp,
                        "relative_humidity_pct": rh, "location": location,
                        "source": source, "sensor_id": sensor_id
                    })
                    invalidate_model()
                    st.success("Ölçüm kaydedildi.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Ölçüm kaydedilemedi: {e}")
        rid = options[selected]
        rdf = readings_df(rid)
        if not rdf.empty:
            st.dataframe(rdf, use_container_width=True, hide_index=True)
            st.plotly_chart(px.line(rdf, x="recorded_at", y="temperature_c",
                                    color="stage", markers=True,
                                    title="Sıcaklık geçmişi (°C)"), use_container_width=True)
            rhdf = rdf.dropna(subset=["relative_humidity_pct"])
            if not rhdf.empty:
                st.plotly_chart(px.line(rhdf, x="recorded_at", y="relative_humidity_pct",
                                        color="stage", markers=True,
                                        title="Bağıl nem geçmişi (%)"), use_container_width=True)
        else:
            st.caption("Bu parti için henüz ölçüm yok.")

with tab3:
    st.subheader("Periyodik kalite değerlendirmesi")
    if batches.empty:
        st.warning("Önce bir parti oluşturun.")
    else:
        options = {f"{r.batch_code} (ID: {r.id})": int(r.id) for _, r in batches.iterrows()}
        selected = st.selectbox("Parti", list(options.keys()), key="quality_batch")
        with st.form("quality_form"):
            checked_day = st.date_input("Kontrol tarihi", value=date.today(), key="qd")
            checked_time = st.time_input("Kontrol saati", value=datetime.now().time().replace(second=0, microsecond=0), key="qt")
            checked = datetime.combine(checked_day, checked_time)
            c1, c2, c3 = st.columns(3)
            firm = c1.number_input("Sertlik", min_value=0.0, value=None, step=0.1, placeholder="Boş bırakılabilir")
            wgt = c2.number_input("Ağırlık (g)", min_value=0.0, value=None, step=1.0, placeholder="Boş bırakılabilir")
            color = c3.number_input("Renk skoru (protokolünüzü tanımlayın)", min_value=0.0, value=None, step=0.1, placeholder="Boş bırakılabilir")
            c4, c5 = st.columns(2)
            decay = c4.number_input("Çürüme oranı (%)", min_value=0.0, max_value=100.0, value=None, step=0.5, placeholder="Boş bırakılabilir")
            visual = c5.number_input("Görsel kalite skoru (ölçeğinizi tanımlayın)", min_value=0.0, value=None, step=0.1, placeholder="Boş bırakılabilir")
            qnotes = st.text_area("Kontrol yöntemi / not")
            qok = st.form_submit_button("Kalite ölçümünü kaydet")
            if qok:
                try:
                    add_quality({
                        "batch_id": options[selected], "checked_at": checked.isoformat(),
                        "firmness": firm, "weight_g": wgt,
                        "color_score": color, "decay_pct": decay,
                        "visual_score": visual, "notes": qnotes
                    })
                    invalidate_model()
                    st.success("Kalite ölçümü kaydedildi.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Kalite ölçümü kaydedilemedi: {e}")
        qdf = quality_df(options[selected])
        if not qdf.empty:
            st.dataframe(qdf, use_container_width=True, hide_index=True)
            if qdf.firmness.notna().any():
                st.plotly_chart(px.line(qdf, x="checked_at", y="firmness",
                                        markers=True, title="Sertlik değişimi"), use_container_width=True)
            st.plotly_chart(px.line(qdf, x="checked_at", y="decay_pct",
                                    markers=True, title="Çürüme oranı değişimi (%)"), use_container_width=True)

with tab4:
    st.subheader("Deneysel kalan raf ömrü modeli")
    st.markdown("""
    Model, önceden tanımlanmış kalite endpoint'ine (bu prototipte çürüme oranı eşiği) ulaşana kadar
    yapılan periyodik kalite kontrollerini kullanır. Her kontrol anında yalnızca o ana kadar toplanan
    sıcaklık/nem verileri modele verilir; hedef, endpoint'e kalan gündür.
    """)
    st.warning("Çürüme oranı eşiği araştırma protokolünde önceden belirlenmelidir. Bu eşik gıda güvenliği veya tüketilebilirlik ölçütü değildir.")
    if batches.empty:
        st.warning("Analiz için önce parti, çevresel ölçüm ve kalite kaydı oluşturun.")
    else:
        decay_limit = st.number_input("Araştırma endpoint'i: çürüme oranı eşiği (%)", min_value=0.1, max_value=100.0, value=5.0, step=0.5)
        all_r = readings_df()
        all_q = quality_df()
        from shelf_life import build_landmark_dataset, current_batch_features
        train_df = build_landmark_dataset(batches, all_r, all_q, decay_limit)
        n_batches = train_df.batch_id.nunique() if not train_df.empty else 0
        st.write(f"Endpoint'e ulaşmış ve öncesinde kalite kontrolü bulunan bağımsız parti: **{n_batches}**")
        if not train_df.empty:
            st.dataframe(train_df, use_container_width=True, hide_index=True)
        st.caption("Endpoint'e henüz ulaşmayan partiler sağdan sansürlüdür; bu temel prototipte eğitim etiketine dönüştürülmez.")
        if st.button("Modeli parti bazında çapraz doğrula ve kalibre et", disabled=n_batches < 8):
            try:
                model, metrics, n = train_model(train_df)
                st.session_state["apple_model"] = model
                st.session_state["apple_model_metrics"] = metrics
                st.session_state["apple_model_decay_limit"] = float(decay_limit)
                MODEL_DIR.mkdir(parents=True, exist_ok=True)
                joblib.dump(model, MODEL_FILE)
                MODEL_META.write_text(json.dumps({
                    "model_version": "apple-rf-1.1",
                    "decay_limit": float(decay_limit),
                    "metrics": metrics,
                    "trained_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                    "feature_schema": "shelf_life.FEATURES"
                }, ensure_ascii=False, indent=2), encoding="utf-8")
                save_calibration(
                    "RandomForestRegressor",
                    f"Çürüme oranı >= %{decay_limit:g}", n,
                    metrics["batch_mae_days"], metrics["r2_landmark_weighted"],
                    json.dumps(metrics, ensure_ascii=False),
                    "GroupKFold: parti bazlı; MAE eşit parti ağırlıklı olarak kaydedildi."
                )
                st.success(f"Model kalibre edildi. Bağımsız parti sayısı: {n}")
            except Exception as e:
                st.error(f"Model kalibre edilemedi: {e}")
        if n_batches < 8:
            st.info("Model tahminini etkinleştirmek için en az 8 bağımsız partide endpoint'e ulaşan kalite verisi ve endpoint öncesi ölçümler gerekir. Daha fazla parti ve farklı hasat dönemleri daha güvenilir değerlendirme sağlar.")
        if ("apple_model" in st.session_state and
                st.session_state.get("apple_model_decay_limit") == float(decay_limit)):
            metrics = st.session_state["apple_model_metrics"]
            st.metric("Eşit parti ağırlıklı çapraz doğrulama MAE", f"{metrics['batch_mae_days']:.1f} gün")
            st.caption(f"Ölçüm satırı MAE: {metrics['landmark_mae_days']:.1f} gün · {metrics['landmarks']} kontrol noktası · {metrics['independent_batches']} bağımsız parti")
            r2v = metrics["r2_landmark_weighted"]
            st.metric("Çapraz doğrulama R² (kontrol noktası bazlı)", f"{r2v:.2f}" if np.isfinite(r2v) else "Hesaplanamadı")
            choices = {f"{r.batch_code} (ID: {r.id})": int(r.id) for _, r in batches.iterrows()}
            selected = st.selectbox("Kalan süre tahmini yapılacak parti", list(choices.keys()))
            bid = choices[selected]
            b = batches[batches.id == bid].iloc[0]
            rr = all_r[all_r.batch_id == bid]
            current_q = all_q[all_q.batch_id == bid].copy()
            current_q["decay_pct"] = pd.to_numeric(current_q.decay_pct, errors="coerce")
            already_crossed = (not current_q.empty and current_q.decay_pct.ge(decay_limit).fillna(False).any())
            if already_crossed:
                st.warning("Bu parti kayıtlı kalite kontrollerinde tanımlı endpoint'e ulaşmış. Kalan süre tahmini gösterilmiyor.")
            else:
                from shelf_life import current_batch_features
                feat = current_batch_features(b, rr)
                if feat is None:
                    st.warning("Bu parti için geçerli ve hasat sonrası sıcaklık kaydı bulunamadı.")
                else:
                    try:
                        remaining = predict_total_days(st.session_state["apple_model"], feat)
                        st.metric("Modelin tahmin ettiği kalan süre", f"{remaining:.1f} gün")
                    except Exception as e:
                        st.error(f"Tahmin üretilemedi: {e}")
                    st.caption("Bu çıktı, deneysel kalite endpoint'ine kalan süre tahminidir; ticari raf ömrü garantisi veya güvenli tüketim kararı değildir. Model yalnızca eğitim verisinin temsil ettiği koşullarda anlamlıdır.")
        elif "apple_model" in st.session_state:
            st.warning("Endpoint eşiği değişti. Yeni eşik için modeli yeniden kalibre etmelisin.")
        history = calibrations_df()
        if not history.empty:
            with st.expander("Önceki kalibrasyon kayıtları"):
                st.dataframe(history, use_container_width=True, hide_index=True)

with tab5:
    st.subheader("Verileri CSV olarak indir")
    bdf = batches_df()
    rdf = readings_df()
    qdf = quality_df()
    for label, df, filename in [
        ("Partiler", bdf, "apple_batches.csv"),
        ("Çevresel ölçümler", rdf, "apple_readings.csv"),
        ("Kalite ölçümleri", qdf, "apple_quality_checks.csv")
    ]:
        st.markdown(f"**{label}**")
        st.download_button(f"{label} CSV indir", df.to_csv(index=False).encode("utf-8-sig"),
                           file_name=filename, mime="text/csv")
        st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()
st.caption("AgroTrack Global • Apple pilot | Experimental decision support only; not a food-safety or legal expiry determination.")
