import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AppRoutes } from "../app/App";

describe("AppRoutes", () => {
  it("renders Doctor Workspace on /doctor", () => {
    render(
      <MemoryRouter initialEntries={["/doctor"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Doctor Workspace" })).toBeInTheDocument();
  });

  it("renders Patient Summary on /patient", () => {
    render(
      <MemoryRouter initialEntries={["/patient"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Patient Summary" })).toBeInTheDocument();
  });
});
