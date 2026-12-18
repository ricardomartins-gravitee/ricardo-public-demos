# ACME Labs: which samples need a person

AURORA-1 has three simulated samples. One is close to its stability date. One must stay in storage because consent was withdrawn. A partner lab can post a result for AURORA-1. An export waits for a data manager.

The studies, the sponsors and the samples are simulated.

```mermaid
flowchart LR
  you([You]) --> desk[Sample desk]
  desk --> tools{{Labs tools}}
  tools --> api{{Labs samples}}
  api --> records[Simulated samples]
```

The hexagons are the Gravitee gateway. The desk calls tools. The tools call the samples API with their own key. A button that posts a result or requests an export calls the API and skips the tools.

- Open the [sample desk](http://localhost:8173). The buttons match the lessons.
- **Gamma Console** is the next tab. Sign in as the platform administrator. The username and password are under **Details**.

## 1. The partner key stays on AURORA-1

### Try

- On the desk, choose **Post an AURORA result**.
- Choose **Post a BIRCH result**.
- Choose **Post BIRCH directly**.

### Look

- The AURORA result is recorded. The partner plan added `X-Acme-Labs-Actor: partner` and `X-Acme-Labs-Study: aurora-1`.
- BIRCH through the gateway is 403. The samples service keeps that key on its own study.
- The direct call records the BIRCH result on port 8172, with no key. That port is the samples service itself.
- In Gamma, open **ACME Labs Samples**, then **Plans**. The Partner plan is the one that adds both headers.

## 2. Ask which samples need a person

### Try

- Choose [Stability window](action:samples-at-risk).
- Choose [Withdrawn consent](action:samples-consent).

### Look

- The stability answer names AUR-100. It has two days left, and its consent is active.
- The consent answer names AUR-101, still in Freezer A.
- The desk called `listStudySamples` on **ACME Labs tools** for `aurora-1`.
- In Gamma, open **ACME Labs tools**. The tools are the three reads. Posting a result and requesting an export are on the API and are not tools.

## 3. An export waits

### Try

- Choose **Request an export**.
- Choose **Export as the partner**.

### Look

- The lab key receives `waiting-for-data-manager`. No file was written.
- The partner key is refused.
- In Gamma, the Lab plan is the first plan on **ACME Labs Samples**.
