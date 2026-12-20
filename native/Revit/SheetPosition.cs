namespace ConstructionSkills.Rvt
{
    internal static class SheetPosition
    {
        // Match Revit's default precision in internal feet, measured in the sheet plane.
        private const double ToleranceFeet = 1e-9;

        internal static bool Matches(double requestedX, double requestedY, double actualX, double actualY)
        {
            double dx = actualX - requestedX, dy = actualY - requestedY;
            return dx * dx + dy * dy <= ToleranceFeet * ToleranceFeet;
        }
    }
}
