# UK Planning Applications for Home Assistant

See what is being proposed near your home, and hear about new applications and
decisions. Covers councils across the UK using the free
[UK PlanIt](https://www.planit.org.uk/) service. No account or API key.

> **A guide only.** PlanIt gathers applications from council websites, so some may be
> late, missing or wrong. Always check the council's own site before relying on a date.
> This project is not affiliated with PlanIt or any council.

## Install

Needs Home Assistant 2026.3.1 or later.

1. Open **Settings > Marketplace** and search for **UK Planning Applications**. On Home Assistant 2026.10 or
   earlier, search in HACS instead.
2. Download it and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and search for **UK Planning
   Applications**.
4. Set the place and distance, and enter your email address.

**Can't find it?** Add it by link instead: `https://github.com/Tom-B-Portfolio/ha-uk-planning-applications`. In
the Marketplace, choose **Add from link**. In HACS, open the menu, choose **Custom
repositories** and add it as an **Integration**.

To follow another place, add the integration again. If it says it is retrying, leave it
for a few minutes: requests are spaced out on purpose.

## What you get for each place

| Entity | What it shows |
| --- | --- |
| Planning news (event) | Fires for each new application and each decision |
| Open planning applications | How many await a decision, with the nearest 25 listed |
| Latest planning application | The address and details of the newest one |
| Planning comment deadlines (calendar) | The last day to comment, where the council gives one |
| Planning last checked | When PlanIt last answered |

It looks at applications submitted in the last 120 days. The first check sets the
starting point, so news begins from the next night.

Around a third of applications have only a postcode-level position, or none at all. Those
with no position cannot be found by distance, and distances for the others are rough.

## Example: tell me about new applications

```yaml
triggers:
  - trigger: state
    entity_id: event.home_planning_news
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.home_planning_news
    attribute: event_type
    state: new_application
actions:
  - action: notify.notify
    data:
      title: New planning application
      message: >-
        {{ trigger.to_state.attributes.address }}:
        {{ trigger.to_state.attributes.description }}
mode: queued
max: 25
```

## Your data and fair use

PlanIt is run for free by one person. This integration checks once a night, at a time that
differs between homes, and leaves at least a minute between requests. PlanIt asks callers
to identify themselves, so your email address, the place and the distance are sent to
PlanIt with each request. They are not sent anywhere else.

## Licences

The code is under the MIT licence. Data comes from UK PlanIt; see its
[acknowledgements](https://www.planit.org.uk/acknowledgements/).
