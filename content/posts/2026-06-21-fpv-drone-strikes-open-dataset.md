---
layout: post
title: "An Open Dataset of Hezbollah FPV Drone Strikes on the IDF in Lebanon"
date: 2026-06-21
categories: drones
image: /img/fpv-drone-strikes/social.png
---

![An Open Dataset of Hezbollah FPV Drone Strikes on the IDF in Lebanon](/img/fpv-drone-strikes/social.png)

The cheapest, fastest-evolving threat on Israel's northern border right now is a $500 quadcopter with a warhead zip-tied to it. Hezbollah has been flying FPV (first-person-view) drones across the frontier and posting the strike videos as propaganda — and every one of those clips is also, whether they like it or not, a piece of intelligence. The camera *is* the weapon's eye. If you watch enough of them, patterns fall out: what gets targeted, from what direction, with what approach profile.

So I started collecting them from OSINT sources. All of them. The result is an open, constantly-updated dataset of Hezbollah FPV drone-strike videos:
**[github.com/itamarwe/fpv-drone-strikes-lebanon-dataset](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset)**.
It's public on purpose. **I want anyone who is trying to understand how the enemy operates — or to build the sensors and algorithms that stop these drones — to be able to start from real data instead of a press release.** This post is what's in it, and a demo of the kind of thing you can pull out of a single clip: a real 3-D flight path, reconstructed straight from the footage.

## What's in the dataset

When I first published this post, the dataset had 95 videos. The December 8, 2026
snapshot used here contains **158 videos** dated **March 25 to June 17, 2026**.
[Catalog snapshot](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset/blob/9dc19eb3f55fd2057b1617e1fc85b0839ac93dee/data/catalog.json)

The repo itself is deliberately lightweight — a catalog with stable links —
while the MP4s and thumbnails live in S3. Each entry is just enough to be useful:

- a **date**,
- a **first-frame thumbnail**,
- a short **description** of the target and location (e.g. *"Merkava tank, Beaufort
  Castle"*, *"Excavator, Majdal Zoun"*), and
- a **download link** to the raw clip.

A couple of representative entries:
[Sholef howitzer, Adaissah (2026-06-06)](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset)
and
[D9 armored bulldozer, Tayr Harfa (2026-06-12)](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset)
— the full table with thumbnails and download links is in the repo README.

## What the enemy is actually striking

I grouped the videos by the targets named in the catalog descriptions. Each clip
counts once. I used **mixed targets** when the description listed both a vehicle
and a separate group of people or a position.

![Catalog videos by target type. Tanks lead with 38 clips. Engineering vehicles appear in 21, Namer APCs and personnel in 18 each.](/img/fpv-drone-strikes/target_mix.png)

**Tanks are the largest single group**, with 38 videos. I also counted 21 clips
of engineering vehicles such as bulldozers and excavators, and 14 in the group
that includes Iron Dome launchers, surveillance cameras and counter-drone
systems.

I plotted the same videos by their catalog dates. May accounts for **101 of the
158 clips**. The curve reflects the footage I was able to collect and catalog.

![Cumulative catalog videos by date, reaching 158 on June 17, 2026.](/img/fpv-drone-strikes/timeline.png)

## Day, night, and the camera feed

I also went through the flight frames to label the lighting and imaging mode.
**154 of the 158 videos show daylight footage.** Four monochrome clips need
closer review to establish whether they were filmed at night, so I kept them
under **unclear**.

![Day/night breakdown of 158 catalog videos, with 154 showing daylight and four whose time of day is unclear.](/img/fpv-drone-strikes/day_night.png)

Three of those four clips show thermal-style imagery. I plotted the camera-feed
labels by week to see where that footage appears in the collection. The remaining
monochrome clip has an unclear imaging mode. These labels come from the visible
footage, and I kept the reviewed timestamps alongside the figure code.

![Weekly catalog video counts by imaging mode, showing three thermal-style clips in the week beginning June 1 and one unclear clip in the week beginning May 18.](/img/fpv-drone-strikes/night_vision_timeline.png)

## Example — extracting FPV attack paths

To show the kind of analysis this dataset can serve, here's one example end to end.
A strike video is a monocular camera moving through a real scene — exactly the input
that modern feed-forward 3-D reconstruction is built for. So I took **one** clip —
the 2026-06-06 Sholef-howitzer strike near Adaissah — and asked: can I recover the
drone's actual 3-D attack path, with no telemetry, just from the pixels?

The pipeline is short, and I kept all of it
[in the repo](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset)
alongside the figure code for this post:

![Pipeline: strike video → isolate the FPV footage → VGGT → camera poses + point cloud → flight path](/img/fpv-drone-strikes/pipeline.png)

The one non-obvious step is the first one. These clips are *edited propaganda*: they open with title cards and a logo sting, freeze mid-clip to highlight the targets, and end on a replay and a branded outro. None of that is camera motion through a scene — feed it to a reconstructor and it pollutes everything. So before anything else I had to **keep only the stretches that are genuinely FPV flight** (here, roughly seconds 10–20 and 25–37 of a 53-second clip) and drop the title cards, the freeze, and the replay.

Then the real work is done by **[VGGT](https://arxiv.org/abs/2503.11651)** (Visual Geometry Grounded Transformer, Wang et al., CVPR 2025) — a network that takes a set of frames and, in a single forward pass, predicts the camera pose for each frame plus a dense 3-D point cloud of the scene. I sampled the kept footage at 6 frames per second — 129 frames — and ran the real model through the public [facebook/vggt-omega](https://huggingface.co/spaces/facebook/vggt-omega) Space. **The camera centers it recovers, in order, *are* the drone's flight path.**

Here's the extraction. On the left is the actual FPV feed — the drone's own view, sweeping over terrain, past buildings, onto the target. On the right is the VGGT reconstruction: the scene as a point cloud, and the flight path drawing itself in, one recovered pose per frame, as the view orbits so you can see it's genuinely 3-D.

<video src="/img/fpv-drone-strikes/path_extraction.mp4" autoplay loop muted playsinline style="width:100%; border-radius:8px; margin:1rem 0;"></video>

And the reconstruction on its own — the terrain ahead fanning out from the dense depth estimate, with the approach traced from the launch view (green) down the cyan-to-gold line to the terminal pose over the target:

![VGGT reconstruction of the scene point cloud with the recovered FPV flight path](/img/fpv-drone-strikes/reconstruction_hero.png)

To verify the reconstruction we can re-project that point cloud back through each recovered camera pose and compare it to the frame it came from. The
synthetic views line up with the real footage — the target grows as the drone closes in:

![Re-projecting the point cloud through the recovered camera poses reproduces the real FPV frames, right-side up](/img/fpv-drone-strikes/camera_views.png)

These clips are not survey data. The lenses are heavily distorted, the footage is
compressed and motion-blurred, the sky gives the network almost nothing to hold onto,
and the recovered geometry is good only up to a global scale and rotation — a few of the 129 poses are even bad enough that I flag them as outliers (the red crosses) and interpolate across them. **And yet there's a lot to learn.** From a low-quality propaganda clip and a single forward pass you still get a faithful 3-D reconstruction of the approach. Do that across the whole dataset and the anecdotes turn into distributions: approach corridors, dive angles, standoff distances — the geometry of how these attacks actually unfold.

## Why I'm opening it up

First, because it's already in the public domain. Hezbollah publishes these clips itself, as propaganda — they're scattered across channels and feeds, surfacing and disappearing. I see real value in pulling them into one comprehensive, labelled, durable collection that doesn't vanish when a channel goes down.

And then there's what you can do with it. There's a lot we can learn from footage that's already in the public domain — the paths these drones fly, the methods, the targets — and a real collection like this gives us a better way to evaluate defense techniques and systems against how the threat actually behaves, rather than against a tidy simulation. It's the same reason I went down the rabbit hole of
[designing a microphone array to detect FPV drones](/blog/designing-a-mic-array-for-acoustic-drone-detection/): the physics and the algorithms only get you so far without representative data to point them at.

So the dataset stays public and stays current. If you're researching the threat, building a defense, or just want to understand what's happening on the border with your own eyes:
**[github.com/itamarwe/fpv-drone-strikes-lebanon-dataset](https://github.com/itamarwe/fpv-drone-strikes-lebanon-dataset)**.
Use it, learn from it, and if you have footage that belongs in it, send it my way.
