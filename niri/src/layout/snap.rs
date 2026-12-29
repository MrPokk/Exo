use smithay::utils::{Logical, Point, Rectangle, Size};

/// Default distance from the working area edge (in logical pixels) that activates a snap zone.
pub const DEFAULT_SNAP_THRESHOLD: f64 = 32.;

/// Which edges of an output border another output.
///
/// Snapping is disabled on those edges so that dragging a window between monitors isn't stolen by
/// a snap zone in the middle of the setup.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct BlockedEdges {
    pub left: bool,
    pub right: bool,
    pub top: bool,
    pub bottom: bool,
}

impl BlockedEdges {
    /// Computes blocked edges for the output at `index` from all output rectangles (global logical
    /// coordinates).
    pub fn from_outputs(outputs: &[Rectangle<f64, Logical>], index: usize) -> Self {
        let mut blocked = Self::default();
        let Some(&this) = outputs.get(index) else {
            return blocked;
        };

        const EPS: f64 = 1.;
        for (i, other) in outputs.iter().enumerate() {
            if i == index {
                continue;
            }

            // Vertical overlap means the outputs touch along a vertical edge.
            let overlap_y =
                (this.loc.y + this.size.h).min(other.loc.y + other.size.h) - this.loc.y.max(other.loc.y);
            if overlap_y > EPS {
                if (other.loc.x + other.size.w - this.loc.x).abs() <= EPS {
                    blocked.left = true;
                }
                if (this.loc.x + this.size.w - other.loc.x).abs() <= EPS {
                    blocked.right = true;
                }
            }

            // Horizontal overlap means the outputs touch along a horizontal edge.
            let overlap_x =
                (this.loc.x + this.size.w).min(other.loc.x + other.size.w) - this.loc.x.max(other.loc.x);
            if overlap_x > EPS {
                if (other.loc.y + other.size.h - this.loc.y).abs() <= EPS {
                    blocked.top = true;
                }
                if (this.loc.y + this.size.h - other.loc.y).abs() <= EPS {
                    blocked.bottom = true;
                }
            }
        }

        blocked
    }
}

/// Computes the snap target tile rectangle for the pointer position within the output.
///
/// The returned rectangle is in output logical coordinates, inset by `gap` from the working area
/// and with `gap` between zones. `None` means no zone is active.
pub fn snap_target(
    pointer: Point<f64, Logical>,
    working_area: Rectangle<f64, Logical>,
    gap: f64,
    threshold: f64,
    blocked: BlockedEdges,
) -> Option<Rectangle<f64, Logical>> {
    if working_area.size.w <= 0. || working_area.size.h <= 0. {
        return None;
    }

    let left = !blocked.left && pointer.x - working_area.loc.x <= threshold;
    let right = !blocked.right
        && working_area.loc.x + working_area.size.w - pointer.x <= threshold;
    let top = !blocked.top && pointer.y - working_area.loc.y <= threshold;
    let bottom =
        !blocked.bottom && working_area.loc.y + working_area.size.h - pointer.y <= threshold;

    if !(left || right || top) {
        return None;
    }

    let gap = gap.max(0.);
    let inner = Rectangle::new(
        Point::from((working_area.loc.x + gap, working_area.loc.y + gap)),
        Size::from((
            (working_area.size.w - gap * 2.).max(0.),
            (working_area.size.h - gap * 2.).max(0.),
        )),
    );
    if inner.size.w <= 0. || inner.size.h <= 0. {
        return None;
    }

    let half_w = ((inner.size.w - gap) / 2.).max(0.);
    let half_h = ((inner.size.h - gap) / 2.).max(0.);

    if left && top {
        Some(Rectangle::new(inner.loc, Size::from((half_w, half_h))))
    } else if right && top {
        Some(Rectangle::new(
            Point::from((inner.loc.x + half_w + gap, inner.loc.y)),
            Size::from((half_w, half_h)),
        ))
    } else if left && bottom {
        Some(Rectangle::new(
            Point::from((inner.loc.x, inner.loc.y + half_h + gap)),
            Size::from((half_w, half_h)),
        ))
    } else if right && bottom {
        Some(Rectangle::new(
            Point::from((
                inner.loc.x + half_w + gap,
                inner.loc.y + half_h + gap,
            )),
            Size::from((half_w, half_h)),
        ))
    } else if top {
        Some(inner)
    } else if left {
        Some(Rectangle::new(
            inner.loc,
            Size::from((half_w, inner.size.h)),
        ))
    } else if right {
        Some(Rectangle::new(
            Point::from((inner.loc.x + half_w + gap, inner.loc.y)),
            Size::from((half_w, inner.size.h)),
        ))
    } else {
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn area() -> Rectangle<f64, Logical> {
        Rectangle::new(
            Point::from((0., 40.)),
            Size::from((1920., 1000.)),
        )
    }

    fn pt(x: f64, y: f64) -> Point<f64, Logical> {
        Point::from((x, y))
    }

    #[test]
    fn zones_and_gaps() {
        let wa = area();
        let blocked = BlockedEdges::default();

        // Left half.
        let rect = snap_target(pt(5., 500.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(10., 50.), Size::from((945., 980.))));

        // Right half.
        let rect = snap_target(pt(1915., 500.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(965., 50.), Size::from((945., 980.))));

        // Top full.
        let rect = snap_target(pt(960., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(10., 50.), Size::from((1900., 980.))));

        // Corners.
        let tl = snap_target(pt(5., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(tl, Rectangle::new(pt(10., 50.), Size::from((945., 485.))));
        let tr = snap_target(pt(1915., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(tr, Rectangle::new(pt(965., 50.), Size::from((945., 485.))));
        let bl = snap_target(pt(5., 1035.), wa, 10., 32., blocked).unwrap();
        assert_eq!(bl, Rectangle::new(pt(10., 545.), Size::from((945., 485.))));
        let br = snap_target(pt(1915., 1035.), wa, 10., 32., blocked).unwrap();
        assert_eq!(br, Rectangle::new(pt(965., 545.), Size::from((945., 485.))));

        // Center: nothing.
        assert_eq!(snap_target(pt(960., 500.), wa, 10., 32., blocked), None);

        // Just outside threshold: nothing.
        assert_eq!(snap_target(pt(33., 500.), wa, 10., 32., blocked), None);
    }

    #[test]
    fn blocked_edges_disable_zones() {
        let wa = area();
        let blocked = BlockedEdges {
            left: true,
            ..Default::default()
        };
        assert_eq!(snap_target(pt(5., 500.), wa, 10., 32., blocked), None);
        // Top-left corner still works as top full if left is blocked? Cursor near top and left:
        // left edge is ignored, so it's the top zone.
        let rect = snap_target(pt(5., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(10., 50.), Size::from((1900., 980.))));

        // Right edge blocked but top-right corner falls back to left? No: right edge ignored, top
        // active, left not active -> top full.
        let blocked = BlockedEdges {
            right: true,
            ..Default::default()
        };
        let rect = snap_target(pt(1915., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(10., 50.), Size::from((1900., 980.))));

        // Top blocked: top edge doesn't trigger; left half still works.
        let blocked = BlockedEdges {
            top: true,
            ..Default::default()
        };
        let rect = snap_target(pt(5., 45.), wa, 10., 32., blocked).unwrap();
        assert_eq!(rect, Rectangle::new(pt(10., 50.), Size::from((945., 980.))));
    }

    #[test]
    fn computes_blocked_edges_between_outputs() {
        let outputs = [
            Rectangle::new(pt(0., 0.), Size::from((1920., 1080.))),
            Rectangle::new(pt(1920., 0.), Size::from((2560., 1440.))),
            Rectangle::new(pt(0., 1080.), Size::from((1920., 1080.))),
        ];

        let left = BlockedEdges::from_outputs(&outputs, 0);
        assert!(left.right);
        assert!(left.bottom);
        assert!(!left.left);
        assert!(!left.top);

        let right = BlockedEdges::from_outputs(&outputs, 1);
        assert!(right.left);
        assert!(!right.right);
        assert!(!right.bottom);

        let bottom = BlockedEdges::from_outputs(&outputs, 2);
        assert!(bottom.top);
        assert!(!bottom.bottom);
    }
}
