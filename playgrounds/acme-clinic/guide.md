# ACME Clinic: draft a prior authorization and hold it

Maya Chen and Owen Brooks need a knee MRI. Northwind Health asks for an exam and for therapy notes. The authorization desk reads the chart through the gateway and drafts the packet. A person holds it. The packet is not sent.

The patients, the payer and the notes are simulated.

```mermaid
flowchart LR
  you([You]) --> desk[Authorization desk]
  desk --> tools{{Clinic tools}}
  tools --> chart{{Clinic chart}}
  chart --> records[Simulated chart]
```

The hexagons are the Gravitee gateway. The desk calls tools. The tools call the chart with their own key. A button that holds a packet calls the chart API and skips the tools.

- Open the [authorization desk](http://localhost:8171). The buttons match the lessons.
- **Gamma Console** is the next tab. Sign in as the platform administrator. The username and password are under **Details**.

## 1. A key, or the gateway refuses the chart

### Try

- On the desk, choose **Chart, no key**.
- Choose **Chart, clinic key**.
- Choose **Chart, direct**.

### Look

- The call with no key stops at the gateway.
- The clinic key returns Maya Chen's chart: the exam and the therapy note.
- The direct call returns the same chart from port 8170, with no key. That port is the chart itself.
- In Gamma, open **ACME Clinic Chart**, then **Plans**. The Clinic plan adds `X-Acme-Clinic-Actor: clinic`.

## 2. The patient reads a released result

### Try

- Choose **Chart, patient key**.
- Choose **Released result, patient key**.

### Look

- The chart answers 403. The patient plan added `X-Acme-Clinic-Actor: patient`, and the chart keeps the chart for the clinic.
- The released result is Maya's blood count. The prior MRI stays off that list.
- In Gamma, the Patient plan is the second plan on **ACME Clinic Chart**.

## 3. Draft the packet, then hold it

### Try

- Choose [Draft Maya Chen](action:draft-maya).
- Choose [Draft Owen Brooks](action:draft-owen).
- Choose **Hold Maya's packet**.
- Choose **Hold as the patient**.

### Look

- Maya's draft is ready. Each citation names a note. The desk called `getChart` and `getPayerRule` on **ACME Clinic tools**.
- Owen's draft names the missing therapy note.
- Holding Maya's packet answers `waiting-for-clinician`. The packet was not sent.
- The patient key cannot hold a packet.
- In Gamma, open **ACME Clinic tools**. The tools are the five reads. `holdPacket` is on the chart API and is not a tool.
