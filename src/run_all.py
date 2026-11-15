"""Run the whole pipeline: load -> analysis and figures -> Excel workbook -> deck -> README."""
import analysis
import deck
import excel_dashboard
import load
import render_readme

if __name__ == "__main__":
    analysis.main(load.build())
    print("workbook:", excel_dashboard.build())
    print("deck:", deck.build())
    print("readme:", render_readme.render())
