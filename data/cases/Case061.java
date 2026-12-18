package com.example.app.testcode;

import java.io.IOException;
import javax.servlet.ServletException;
import javax.servlet.annotation.WebServlet;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

@WebServlet(value = "/app/Case061")
public class Case061 extends HttpServlet {

    private static final long serialVersionUID = 1L;

    @Override
    public void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        doPost(request, response);
    }

    @Override
    public void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        response.setContentType("text/html;charset=UTF-8");

        com.example.app.helpers.SeparateClassRequest scr =
                new com.example.app.helpers.SeparateClassRequest(request);
        String param = scr.getTheParameter("Case061");
        if (param == null) param = "";

        String bar = param;
        if (param != null && param.length() > 1) {
            StringBuilder sbxyz42704 = new StringBuilder(param);
            bar = sbxyz42704.replace(param.length() - "Z".length(), param.length(), "Z").toString();
        }

        request.getSession().putValue(bar, "10340");

        response.getWriter()
                .println(
                        "Item: '"
                                + com.example.app.helpers.Utils.encodeForHTML(bar)
                                + "' with value: 10340 saved in session.");
    }
}
